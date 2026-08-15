from pathlib import Path

import pytest

from tiktok_core import (
    MAX_VIDEO_BYTES,
    assert_within_telegram_limit,
    build_video_filename,
    choose_download_handler,
    extract_media_url,
    extract_tiktok_url,
    is_invalid_redirect,
    is_slideshow_url,
    parse_rehydration_json,
)

FIXTURES = Path(__file__).parent / "fixtures"


def _video_payload(play_addr: str = "", download_addr: str = "") -> dict:
    return {
        "__DEFAULT_SCOPE__": {
            "webapp.video-detail": {
                "itemInfo": {
                    "itemStruct": {
                        "video": {
                            "playAddr": play_addr,
                            "downloadAddr": download_addr,
                        }
                    }
                }
            }
        }
    }


def test_extract_tiktok_url_vm():
    text = "look https://vm.tiktok.com/ZNdcKMW4v/ please"
    assert extract_tiktok_url(text) == "vm.tiktok.com/ZNdcKMW4v/"


def test_extract_tiktok_url_vt():
    text = "https://vt.tiktok.com/ZSyocyuAf/"
    assert extract_tiktok_url(text) == "vt.tiktok.com/ZSyocyuAf/"


def test_extract_tiktok_url_full():
    text = "https://www.tiktok.com/@user/video/1234567890"
    assert extract_tiktok_url(text) == "www.tiktok.com/@user/video/1234567890"


def test_extract_tiktok_url_missing():
    assert extract_tiktok_url("no link here") is None
    assert extract_tiktok_url("") is None


def test_invalid_redirect_detection():
    assert is_invalid_redirect("https://www.tiktok.com/?_r=1")
    assert is_invalid_redirect("https://www.tiktok.com/?_r=1&lang=en")
    assert not is_invalid_redirect(
        "https://www.tiktok.com/@user/video/1234567890?_r=1"
    )


def test_slideshow_and_handler_choice():
    photo = "https://www.tiktok.com/@user/photo/123"
    video = "https://www.tiktok.com/@user/video/123"
    assert is_slideshow_url(photo)
    assert not is_slideshow_url(video)
    assert choose_download_handler(photo) == "slideshow"
    assert choose_download_handler(video) == "video"


def test_build_video_filename():
    url = "https://www.tiktok.com/@vkusnie_resepti_/video/7263102631281724715?_r=1"
    assert build_video_filename(url) == "@vkusnie_resepti__video_7263102631281724715.mp4"


def test_assert_within_telegram_limit():
    assert_within_telegram_limit(None)
    assert_within_telegram_limit(MAX_VIDEO_BYTES - 1)
    with pytest.raises(Exception, match="413"):
        assert_within_telegram_limit(MAX_VIDEO_BYTES)
    with pytest.raises(Exception, match="413"):
        assert_within_telegram_limit(str(MAX_VIDEO_BYTES + 1))


def test_extract_media_url_prefers_play_addr():
    data = _video_payload(play_addr="https://cdn.example/play.mp4", download_addr="https://cdn.example/dl.mp4")
    assert extract_media_url(data) == "https://cdn.example/play.mp4"


def test_extract_media_url_falls_back_to_download_addr():
    data = _video_payload(play_addr="", download_addr="https://cdn.example/dl.mp4")
    assert extract_media_url(data) == "https://cdn.example/dl.mp4"


def test_extract_media_url_missing_raises():
    with pytest.raises(ValueError, match="Unable to get tiktok download URL"):
        extract_media_url({})
    with pytest.raises(ValueError, match="Unable to get tiktok download URL"):
        extract_media_url(_video_payload(play_addr="", download_addr=""))


def test_parse_rehydration_json_from_fixture():
    html = (FIXTURES / "rehydration_page.html").read_text(encoding="utf-8")
    data = parse_rehydration_json(html)
    assert data is not None
    assert extract_media_url(data) == "https://cdn.example/play.mp4"


def test_parse_rehydration_json_missing_script():
    assert parse_rehydration_json("<html><body>no data</body></html>") is None


def test_parse_rehydration_json_invalid_json():
    html = (
        '<script id="__UNIVERSAL_DATA_FOR_REHYDRATION__">'
        "{not-json}"
        "</script>"
    )
    assert parse_rehydration_json(html) is None
