"""Checks Gmail for new Vinted emails (sales, offers, messages) and forwards them to Telegram.

Emails are read without being marked as read. Each one handled gets the Gmail
label "resale-bot-seen" so it is never sent to you twice.
"""
import email
import html
import imaplib
import re
from email.header import decode_header, make_header

from . import config, telegram

LABEL = "resale-bot-seen"


def _decode(value):
    try:
        return str(make_header(decode_header(value or "")))
    except Exception:
        return value or ""


def _body_snippet(msg, limit=350):
    text = ""
    for part in msg.walk():
        ctype = part.get_content_type()
        if ctype in ("text/plain", "text/html") and not part.get_filename():
            payload = part.get_payload(decode=True) or b""
            text = payload.decode(part.get_content_charset() or "utf-8", errors="replace")
            if ctype == "text/html":
                text = re.sub(r"(?is)<(script|style).*?</\1>", " ", text)
                text = re.sub(r"<[^>]+>", " ", text)
                text = html.unescape(text)
            if ctype == "text/plain":
                break
    text = re.sub(r"\s+", " ", text).strip()
    return text[:limit] + ("…" if len(text) > limit else "")


def check():
    if not (config.GMAIL_ADDRESS and config.GMAIL_APP_PASSWORD):
        print("mail: not configured, skipping")
        return
    box = imaplib.IMAP4_SSL("imap.gmail.com")
    box.login(config.GMAIL_ADDRESS, config.GMAIL_APP_PASSWORD)
    box.select("INBOX")
    query = f'from:vinted newer_than:3d -label:{LABEL}'
    typ, data = box.uid("SEARCH", "X-GM-RAW", f'"{query}"')
    uids = data[0].split() if typ == "OK" and data and data[0] else []
    sent = 0
    for uid in uids:
        typ, parts = box.uid("FETCH", uid, "(BODY.PEEK[])")
        if typ != "OK" or not parts or not isinstance(parts[0], tuple):
            continue
        msg = email.message_from_bytes(parts[0][1])
        subject = _decode(msg.get("Subject"))
        if any(k in subject.lower() for k in config.ALERT_KEYWORDS) or "all" in config.ALERT_KEYWORDS:
            icon = "💰" if re.search(r"sold|bought|purchas|order", subject, re.I) else "🔔"
            snippet = _body_snippet(msg)
            telegram.send_text(config.ALLOWED_CHAT_ID,
                               f"{icon} <b>Vinted: {html.escape(subject)}</b>\n\n{html.escape(snippet)}")
            sent += 1
        box.uid("STORE", uid, "+X-GM-LABELS", LABEL)
    box.logout()
    print(f"mail: {len(uids)} checked, {sent} alerts sent")
