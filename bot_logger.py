import logging
import requests
import traceback
import sys

class TelegramErrorHandler(logging.Handler):
    def __init__(self, bot_token, chat_id):
        super().__init__(level=logging.ERROR)
        self.bot_token = bot_token
        self.chat_id = chat_id

    def emit(self, record):
        try:
            # Base message (level + message)
            msg = self.format(record)

            # --- Add traceback if exc_info=True ---
            if record.exc_info:
                tb = "".join(traceback.format_exception(*record.exc_info))
            else:
                tb = ""

            # --- Add context (filename, function, line) ---
            context = (
                f"\nFile: {record.pathname}\n"
                f"Function: {record.funcName}\n"
                f"Line: {record.lineno}\n"
            )

            full_msg = f"{msg}{context}"
            if tb:
                full_msg += f"\nTraceback:\n{tb}"

            # Telegram messages cannot exceed 4096 chars
            if len(full_msg) > 4000:
                full_msg = full_msg[:4000] + "...\n(Truncated)"

            url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"
            requests.post(url, json={
                "chat_id": self.chat_id,
                "text": full_msg
            }, timeout=5)

        except Exception:
            pass  # avoid recursion if Telegram fails



def setup_logging(bot_token, chat_id):
    logger = logging.getLogger("my_app")
    logger.setLevel(logging.DEBUG)

    # File handler for all file logs
    file_handler = logging.FileHandler("app.log", encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)

    # File handler for all console logs
    console_handler = logging.StreamHandler(sys.stdout)
    file_handler.setLevel(logging.DEBUG)


    # Telegram handler for critical logs
    tg_handler = TelegramErrorHandler(bot_token, chat_id)
    tg_handler.setLevel(logging.ERROR)

    fmt = logging.Formatter("%(asctime)s - %(levelname)s - %(message)s")

    file_handler.setFormatter(fmt)
    tg_handler.setFormatter(fmt)
    console_handler.setFormatter(fmt)

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    logger.addHandler(tg_handler)

    return logger
