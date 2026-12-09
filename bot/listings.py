"""Reads your Telegram messages, groups photos into items and replies with finished listings."""
import html
import time
import traceback

from . import ai, config, images, telegram

HELP = (
    "<b>How to use me</b>\n"
    "1. Send all the photos for ONE item together (whole item + the tag). "
    "Send them as an album, or one after another.\n"
    "2. Optionally add a note as the caption or straight after, e.g. "
    "<i>worn twice, small mark on cuff, min 25</i>\n"
    "   • <code>min 25</code> = don't price below $25\n"
    "   • <code>price 40</code> = use exactly $40\n"
    "3. Within a few minutes I'll send back clean photos and the listing text. "
    "Save the photos, open Vinted, paste the text, post.\n\n"
    "Send /next between items if you're sending several items quickly."
)

GAP_SECONDS = 30  # separate photos sent within this gap count as the same item


def _photo_file_id(msg):
    if msg.get("photo"):
        return msg["photo"][-1]["file_id"]  # largest size
    doc = msg.get("document") or {}
    if (doc.get("mime_type") or "").startswith("image/"):
        return doc["file_id"]
    return None


def _group_items(messages):
    """Turn a list of messages into items: {chat_id, file_ids, note, last_date}."""
    items, current = [], None
    for msg in messages:
        chat_id = msg["chat"]["id"]
        fid = _photo_file_id(msg)
        text = (msg.get("text") or "").strip()
        caption = (msg.get("caption") or "").strip()

        if fid:
            group = msg.get("media_group_id")
            same_item = (
                current is not None
                and current["chat_id"] == chat_id
                and not current.get("closed")
                and msg["date"] - current["last_date"] <= GAP_SECONDS
                and not (group and current.get("group") and group != current["group"])
            )
            if not same_item:
                current = {"chat_id": chat_id, "file_ids": [], "note": "", "group": group,
                           "last_date": msg["date"]}
                items.append(current)
            current["file_ids"].append(fid)
            current["last_date"] = msg["date"]
            current["group"] = current.get("group") or group
            if caption:
                current["note"] = (current["note"] + " " + caption).strip()
        elif text.lower() in ("/next", "next"):
            if current:
                current["closed"] = True
        elif text.startswith("/"):
            items.append({"chat_id": chat_id, "command": text.split()[0].lower()})
            current = None
        elif text:
            # a note sent just after the photos belongs to that item
            if current and current["chat_id"] == chat_id and msg["date"] - current["last_date"] <= 180:
                current["note"] = (current["note"] + " " + text).strip()
            else:
                items.append({"chat_id": chat_id, "command": "/help"})
    return items


def _listing_message(listing, n_photos):
    e = lambda s: html.escape(str(s or ""))
    colours = ", ".join(listing.get("colours") or [])
    lines = [
        "✅ <b>Listing ready</b> (tap a grey box to copy)",
        "",
        "<b>Title</b>",
        f"<code>{e(listing.get('title'))}</code>",
        "",
        "<b>Description</b>",
        f"<pre>{e(listing.get('description'))}</pre>",
        "",
        f"<b>Price:</b> <code>{e(listing.get('price'))}</code> AUD"
        f"  (range ${e(listing.get('price_low'))}–${e(listing.get('price_high'))})",
        f"<i>{e(listing.get('price_reason'))}</i>",
        "",
        f"<b>Category:</b> {e(listing.get('category'))}",
        f"<b>Brand:</b> {e(listing.get('brand'))}",
        f"<b>Size:</b> {e(listing.get('size'))}",
        f"<b>Condition:</b> {e(listing.get('condition'))}",
        f"<b>Colour:</b> {e(colours)}",
    ]
    if listing.get("material"):
        lines.append(f"<b>Material:</b> {e(listing.get('material'))}")
    lines.append(f"<b>Parcel size:</b> {e(listing.get('parcel_size') or 'Small')}")
    if listing.get("flaws"):
        lines += ["", "⚠️ <b>Flaws mentioned in the listing:</b> " + e("; ".join(listing["flaws"]))]
    if listing.get("check_with_seller"):
        lines += ["", "❓ <b>Please check:</b> " + e("; ".join(listing["check_with_seller"]))]
    lines += ["", f"📸 {n_photos} photo(s) above, best one first."]
    return "\n".join(lines)


def _handle_item(item):
    chat_id = item["chat_id"]
    if "command" in item:
        if item["command"] in ("/start", "/help"):
            telegram.send_text(chat_id, HELP)
        return

    telegram.send_text(chat_id, f"⏳ Got {len(item['file_ids'])} photo(s). Working on it…")
    raw = [telegram.download(fid) for fid in item["file_ids"][:20]]
    small = [images.small_copy_for_ai(r) for r in raw]
    listing = ai.write_listing(small, item.get("note", ""))
    cleaned = images.process(raw, listing["photo_roles"], listing["hero_index"])
    telegram.send_photos(chat_id, cleaned)
    telegram.send_text(chat_id, _listing_message(listing, len(cleaned)))


def poll():
    if not config.TELEGRAM_TOKEN:
        raise SystemExit("TELEGRAM_TOKEN is not set")

    updates = telegram.get_updates()
    if not updates:
        print("poll: nothing new")
        return

    now = time.time()
    messages_by_update = [(u["update_id"], u.get("message")) for u in updates]

    # Setup helper: until TELEGRAM_CHAT_ID is set, just tell the sender their chat ID.
    if not config.ALLOWED_CHAT_ID:
        for uid, msg in messages_by_update:
            if msg:
                telegram.send_text(msg["chat"]["id"],
                                   f"Your chat ID is <code>{msg['chat']['id']}</code>. "
                                   "Add it as the TELEGRAM_CHAT_ID secret on GitHub.")
        telegram.confirm_up_to(updates[-1]["update_id"])
        return

    # Only handle messages that have 'settled' (no new photo for SETTLE_SECONDS),
    # so a set of photos that is still uploading isn't split in two.
    newest_photo_time = max((m["date"] for _, m in messages_by_update if m and _photo_file_id(m)),
                            default=0)
    if newest_photo_time and now - newest_photo_time < config.SETTLE_SECONDS:
        print("poll: photos still arriving, will handle next run")
        return

    mine = [m for _, m in messages_by_update
            if m and str(m["chat"]["id"]) == str(config.ALLOWED_CHAT_ID)]
    items = _group_items(mine)
    print(f"poll: {len(updates)} update(s), {len(items)} item(s)")

    for item in items:
        try:
            _handle_item(item)
        except Exception as exc:
            traceback.print_exc()
            try:
                telegram.send_text(item["chat_id"],
                                   "❌ Sorry, that one failed: " + html.escape(str(exc))[:500] +
                                   "\nTry sending the photos again.")
            except Exception:
                pass

    telegram.confirm_up_to(updates[-1]["update_id"])
