"""Minimal Telegram Bot API client."""
import json
import requests

from . import config

API = "https://api.telegram.org/bot{token}/{method}"
FILE = "https://api.telegram.org/file/bot{token}/{path}"


def call(method, **params):
    url = API.format(token=config.TELEGRAM_TOKEN, method=method)
    files = params.pop("_files", None)
    if files:
        r = requests.post(url, data=params, files=files, timeout=120)
    else:
        r = requests.post(url, json=params, timeout=60)
    data = r.json()
    if not data.get("ok"):
        raise RuntimeError(f"Telegram {method} failed: {data.get('description')}")
    return data["result"]


def get_updates(offset=None):
    params = {"timeout": 0, "allowed_updates": ["message"]}
    if offset is not None:
        params["offset"] = offset
    return call("getUpdates", **params)


def confirm_up_to(update_id):
    """Tell Telegram we've handled everything up to and including update_id."""
    call("getUpdates", offset=update_id + 1, limit=1, timeout=0)


def download(file_id):
    info = call("getFile", file_id=file_id)
    url = FILE.format(token=config.TELEGRAM_TOKEN, path=info["file_path"])
    r = requests.get(url, timeout=120)
    r.raise_for_status()
    return r.content


def send_text(chat_id, text):
    # Telegram caps messages at 4096 characters
    for start in range(0, len(text), 4000):
        call("sendMessage", chat_id=chat_id, text=text[start:start + 4000],
             parse_mode="HTML", disable_web_page_preview=True)


def send_photos(chat_id, jpeg_list, caption=None):
    """Send photos as an album (up to 10 per album) so they are easy to save to your camera roll."""
    for batch_start in range(0, len(jpeg_list), 10):
        batch = jpeg_list[batch_start:batch_start + 10]
        media, files = [], {}
        for i, data in enumerate(batch):
            name = f"photo{batch_start + i + 1}.jpg"
            files[name] = (name, data, "image/jpeg")
            item = {"type": "photo", "media": f"attach://{name}"}
            media.append(item)
        if caption and batch_start == 0:
            media[-1]["caption"] = caption
        if len(media) == 1:
            name = next(iter(files))
            call("sendPhoto", chat_id=chat_id, _files={"photo": files[name]},
                 caption=media[0].get("caption", ""))
        else:
            call("sendMediaGroup", chat_id=chat_id, media=json.dumps(media), _files=files)
