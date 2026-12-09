"""Quick check for waiting Telegram messages, so the heavy photo tools are only
installed when there is actually something to do. Standard library only."""
import json
import os
import urllib.error
import urllib.request


def _get(token, method):
    url = f"https://api.telegram.org/bot{token}/{method}"
    with urllib.request.urlopen(url, timeout=30) as resp:
        return json.load(resp)


def peek():
    token = os.environ.get("TELEGRAM_TOKEN", "").strip()
    has_work = False
    if not token:
        print("TELEGRAM_TOKEN secret is empty or missing")
    else:
        try:
            me = _get(token, "getMe").get("result", {})
            print(f"token OK for bot @{me.get('username')}")
            info = _get(token, "getWebhookInfo").get("result", {})
            if info.get("url"):
                print("bot has a webhook set; removing it so messages can be read")
                _get(token, "deleteWebhook")
            updates = _get(token, "getUpdates?timeout=0&limit=1").get("result")
            has_work = bool(updates)
        except urllib.error.HTTPError as exc:
            print(f"Telegram rejected the token (HTTP {exc.code}); check the TELEGRAM_TOKEN secret")
    line = f"has_work={'true' if has_work else 'false'}"
    print(line)
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a") as f:
            f.write(line + "\n")
