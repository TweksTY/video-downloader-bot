import telebot
from telebot.types import InputMediaVideo
from telebot.types import InputFile
from telebot.types import InlineQueryResultVideo
from telebot.types import InlineQueryResultArticle
from telebot.types import InputTextMessageContent
import time
import os
import requests
import db_init as db
from pathlib import Path
from http import cookiejar
from bot_logger import setup_logging
import random
import subprocess
import glob
from dotenv import load_dotenv

from tiktok_core import (
    URL_REGEX,
    TIKTOK_URL_REGEX,
    assert_within_telegram_limit,
    build_video_filename,
    choose_download_handler,
    extract_media_url,
    extract_tiktok_url,
    is_invalid_redirect,
    parse_rehydration_json,
)

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent

BOT_TOKEN: str = os.getenv("BOT_TOKEN", "")
LOGS_CHAT_ID: str = os.getenv("LOGS_CHAT_ID", "")
VIDEO_PATH: Path = Path(os.getenv("VIDEO_PATH", str(BASE_DIR / "videos")))
SLIDE_PATH: Path = Path(os.getenv("SLIDE_PATH", str(BASE_DIR / "slides")))
THUMBNAIL_URL: str = os.getenv(
    "THUMBNAIL_URL",
    "https://example.com/thumbnails/success.jpeg",
)
SERVER_VIDEO_PATH: str = os.getenv(
    "SERVER_VIDEO_PATH",
    "https://example.com/videos/",
)
COOKIES_PATH: Path = Path(os.getenv("COOKIES_PATH", str(BASE_DIR / "cookies.txt")))
DB_PATH: Path = Path(os.getenv("DB_PATH", str(BASE_DIR / "tiktokbot.db")))

HEADERS: dict = {
    "Accept-Encoding": "gzip, deflate, sdch",
    "Accept-Language": "en-US,en;q=0.8",
    "Upgrade-Insecure-Requests": "1",
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/56.0.2924.87 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    "Cache-Control": "max-age=0",
    "Connection": "keep-alive",
}

UNKNOWN_ERROR_MSG: str = "An unknown error occurred. Contact @tweksty"
FILE_TOO_LARGE_MSG: str = "Error. The video is too large"
INCORRECT_URL_MSG: str = "Failed to download the video: invalid link."

INLINE_INCORRECT_URL_MSG: str = "Error. Invalid link"
INLINE_ENTER_URL_MSG: str = "Enter a TikTok link"

INLINE_INCORRECT_URL_ARTICLE: InlineQueryResultArticle = InlineQueryResultArticle(
    id="1234",
    title=INLINE_INCORRECT_URL_MSG,
    input_message_content=InputTextMessageContent(INLINE_INCORRECT_URL_MSG),
)
INLINE_ENTER_URL_ARTICLE: InlineQueryResultArticle = InlineQueryResultArticle(
    id="1237",
    title=INLINE_ENTER_URL_MSG,
    input_message_content=InputTextMessageContent(INLINE_ENTER_URL_MSG),
)
INLINE_UNKNOWN_ERROR_ARTICLE: InlineQueryResultArticle = InlineQueryResultArticle(
    id="1236",
    title=UNKNOWN_ERROR_MSG,
    input_message_content=InputTextMessageContent(UNKNOWN_ERROR_MSG),
)
INLINE_FILE_TOO_LARGE_ARTICLE: InlineQueryResultArticle = InlineQueryResultArticle(
    id="1238",
    title=FILE_TOO_LARGE_MSG,
    input_message_content=InputTextMessageContent(FILE_TOO_LARGE_MSG),
)

if not BOT_TOKEN:
    raise SystemExit(
        "BOT_TOKEN is not set. Copy .env.example to .env and fill in your token."
    )

VIDEO_PATH.mkdir(parents=True, exist_ok=True)
SLIDE_PATH.mkdir(parents=True, exist_ok=True)

# setup logger
botLogger = setup_logging(BOT_TOKEN, LOGS_CHAT_ID)

# initialize database
db.initialize(connection=db.get_connection(DB_PATH))

# load cookies from file
cookies: cookiejar = cookiejar.MozillaCookieJar(filename=str(COOKIES_PATH))
cookies.load(ignore_discard=True)

bot: telebot.TeleBot = telebot.TeleBot(BOT_TOKEN)


@bot.message_handler(regexp=URL_REGEX)
def handle_message(message):
    text: str = message.text
    if "tiktok.com" in text:
        botLogger.info(
            f"Received TikTok download request: {text} from {message.from_user.username}"
        )
        url = extract_tiktok_url(text)
        res = requests.get(f"https://{url}", allow_redirects=True)
        redirect_url: str = res.url

        filename: str | None = None
        bot_message = None
        if is_invalid_redirect(redirect_url):
            botLogger.warning(f"Failed to download TikTok from {url}. Invalid link.")
            bot_message = bot.reply_to(message=message, text=INCORRECT_URL_MSG)
            return

        try:
            if choose_download_handler(redirect_url) == "slideshow":
                bot_message = bot.reply_to(
                    message=message,
                    text=(
                        f"Downloading TikTok from {url}. "
                        "This is a slideshow, so it may take about a minute."
                    ),
                )
            else:
                bot_message = bot.reply_to(
                    message=message,
                    text=f"Downloading TikTok from {url}",
                )

            filename = get_video(redirect_url)

        except Exception as e:
            if "413" in e.__str__():
                botLogger.warning(
                    f"Failed to download TikTok {url} from {message.from_user.username}. File too large"
                )
                bot.edit_message_text(
                    text=FILE_TOO_LARGE_MSG,
                    chat_id=bot_message.chat.id,
                    message_id=bot_message.message_id,
                )
            else:
                botLogger.error(
                    f"Failed to download TikTok {url} from {message.from_user.username}. Unknown error",
                    exc_info=True,
                )
                bot.edit_message_text(
                    text=UNKNOWN_ERROR_MSG,
                    chat_id=bot_message.chat.id,
                    message_id=bot_message.message_id,
                )
            return

        try:
            bot.edit_message_media(
                media=InputMediaVideo(media=InputFile(VIDEO_PATH / filename)),
                chat_id=bot_message.chat.id,
                message_id=bot_message.message_id,
            )
            botLogger.info(
                f"TikTok {url} from {message.from_user.username} downloaded and sent successfully"
            )
        except Exception:
            bot.edit_message_text(
                text=UNKNOWN_ERROR_MSG,
                chat_id=bot_message.chat.id,
                message_id=bot_message.message_id,
            )
            botLogger.error(
                f"Failed to send TikTok {url} from {message.from_user.username}. Unknown error",
                exc_info=True,
            )
        finally:
            os.remove(VIDEO_PATH / filename)
            botLogger.info(f"File {VIDEO_PATH / filename} deleted successfully")


@bot.inline_handler(lambda m: True)
def handle_inline_message(message):
    text: str = message.query

    botLogger.info(
        f"Received TikTok download request: {text} from {message.from_user.username}"
    )
    if "tiktok.com" not in text:
        botLogger.warning(f"Failed to download TikTok from {text}. Invalid link.")
        bot.answer_inline_query(inline_query_id=message.id, results=[INLINE_ENTER_URL_ARTICLE])
        return

    url = extract_tiktok_url(text)

    if url is None:
        botLogger.warning(f"Failed to download TikTok from {text}. Invalid link.")
        bot.answer_inline_query(
            inline_query_id=message.id, results=[INLINE_INCORRECT_URL_ARTICLE]
        )
        return

    res = requests.get(f"https://{url}", allow_redirects=True)
    redirect_url: str = res.url

    if is_invalid_redirect(redirect_url):
        botLogger.warning(f"Failed to download TikTok from {url}. Invalid link.")
        bot.answer_inline_query(
            inline_query_id=message.id, results=[INLINE_INCORRECT_URL_ARTICLE]
        )
        return

    filename: str | None = None

    try:
        filename = get_video(redirect_url)
    except Exception as e:
        if "413" in e.__str__():
            botLogger.warning(
                f"Failed to download TikTok {url} from {message.from_user.username}. File too large"
            )
            bot.answer_inline_query(
                inline_query_id=message.id, results=[INLINE_FILE_TOO_LARGE_ARTICLE]
            )
        else:
            botLogger.error(
                f"Failed to download TikTok {url} from {message.from_user.username}. Unknown error",
                exc_info=True,
            )
            bot.answer_inline_query(
                inline_query_id=message.id, results=[INLINE_UNKNOWN_ERROR_ARTICLE]
            )
        return

    try:
        id = db.insert_file(filename)
        result = InlineQueryResultVideo(
            id=id,
            video_url=f"{SERVER_VIDEO_PATH}{filename}",
            mime_type="video/mp4",
            title=filename,
            thumbnail_url=THUMBNAIL_URL,
        )
        bot.answer_inline_query(inline_query_id=message.id, results=[result])
        botLogger.info(
            f"TikTok {url} from {message.from_user.username} downloaded and sent successfully"
        )
    except Exception:
        botLogger.error(
            f"Failed to send TikTok {url} from {message.from_user.username}. Unknown error",
            exc_info=True,
        )
        bot.answer_inline_query(
            inline_query_id=message.id, results=[INLINE_UNKNOWN_ERROR_ARTICLE]
        )
    finally:
        time.sleep(20)
        os.remove(VIDEO_PATH / filename)
        botLogger.info(f"File {VIDEO_PATH / filename} deleted successfully")


def get_video(url: str) -> str:
    if choose_download_handler(url) == "slideshow":
        filename = create_video_from_slides(url)
    else:
        filename = save_tiktok(f"{url}")

    if filename is None:
        raise FileNotFoundError("Couldn't download a file")
    return filename


def get_tiktok_json(video_url):
    global cookies
    try:
        tt = requests.get(video_url, headers=HEADERS, cookies=cookies, timeout=20)
    except Exception:
        botLogger.error(
            f"Failed to access the page {video_url}",
            exc_info=True,
        )
        return

    with open("response.html", "w", encoding="utf-8") as file:
        file.write(tt.text)

    return parse_rehydration_json(tt.text)


def save_tiktok(video_url):
    if "cookies" not in globals():
        raise Exception("Cookies are not initialized")
    tt_json = get_tiktok_json(video_url)
    if not tt_json:
        raise Exception("Unable to get tiktok download URL")

    video_fn = build_video_filename(video_url)
    tt_video_url = extract_media_url(tt_json)
    HEADERS["referer"] = "https://www.tiktok.com/"

    botLogger.info(tt_video_url)
    video_headers = requests.head(
        tt_video_url, allow_redirects=True, headers=HEADERS, cookies=cookies
    )
    assert_within_telegram_limit(video_headers.headers.get("Content-Length"))
    tt_video = requests.get(
        tt_video_url, allow_redirects=True, headers=HEADERS, cookies=cookies
    )
    with open(VIDEO_PATH / video_fn, "wb") as fn:
        fn.write(tt_video.content)
    botLogger.info(f"Video {video_url} saved to {VIDEO_PATH}")
    return video_fn


def create_video_from_slides(url: str) -> str:
    img_name: str = str(random.randint(1, 1000))
    img_path: Path = SLIDE_PATH / img_name
    subprocess.run(
        [
            "gallery-dl",
            "--directory",
            f"{SLIDE_PATH}",
            "--filename",
            f"{img_name}{{num:?_//>1}}.{{extension}}",
            f"{url}",
        ]
    )
    result = subprocess.run(
        [
            "ffmpeg",
            "-stream_loop",
            "-1",
            "-i",
            f"{img_path}.mp3",
            "-framerate",
            "8",
            "-i",
            f"{img_path}_%d.jpg",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-shortest",
            "-r",
            "1",
            str(VIDEO_PATH / (f"{img_name}.mp4")),
        ]
    )
    for f in glob.glob(f"{img_path}_*.jpg"):
        os.remove(f)
    os.remove(f"{img_path}.mp3")
    if result.returncode == 0:
        return img_name + ".mp4"


if __name__ == "__main__":
    bot.infinity_polling()
