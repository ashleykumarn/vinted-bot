"""Quick check for waiting Telegram messages, so the heavy photo tools are only
installed when there is actually something to do. Standard library only."""
import json
import os
import urllib.request


def peek():
    token = os.environ.get("TELEGRAM_TOKEN", "").strip()
    has_work = False
    if token:
        url = f"https://api.telegram.org/bot{token}/getUpdates?timeout=0&limit=1"
        with urllib.request.urlopen(url, timeout=30) as resp:
            has_work = bool(json.load(resp).get("result"))
    line = f"has_work={'true' if has_work else 'false'}"
    print(line)
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a") as f:
            f.write(line + "\n")
