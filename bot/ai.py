"""Looks at the photos (including the tag) and writes a Vinted listing with a price."""
import base64
import json
import re

import requests

from . import config

PROMPT = """You are helping a private seller in Australia list a pre-owned clothing item on Vinted Australia.

You will get photos of ONE item. Usually one photo is the brand/size/care tag; the others show the item.
The seller's note (may be empty): "{note}"

Do the following:
1. Read the tag photos for brand, size, fabric and anything else useful.
2. Work out what the item is, its colour and condition. Be honest: if you see wear, pilling, stains,
   marks or damage, mention it in the description and in "flaws". Never invent features you can't see.
3. Write a Vinted listing in plain, friendly Australian English. No hashtags, no emojis, no hype words
   like "stunning" or "must-have". The description should be 3 to 6 short lines covering what it is,
   fit/size, fabric, condition and any flaws.
4. Suggest a price in AUD for Vinted Australia, aiming to "{price_style}". Base it on typical
   second-hand prices for this brand and condition (high-street brands usually resell for 15-35% of
   retail, premium and designer brands for more). Whole dollars only.
5. For each photo, in the order given, say whether it is "product" (whole item shown, good for a
   cut-out), "tag" (label/tag close-up), "detail" (close-up of fabric, buttons etc.) or "flaw"
   (close-up of damage). Pick the best whole-item photo as hero_index (0-based).

Vinted conditions are exactly one of: "New with tags", "New without tags", "Very good", "Good", "Satisfactory".
Parcel size is one of: "Small", "Medium", "Large" (most clothes are Small; coats and boots are Medium).

Reply with JSON only, in this shape:
{{
  "title": "max 60 characters, brand + item + key detail, e.g. 'Zara double-breasted blazer, navy'",
  "description": "the listing description",
  "brand": "",
  "category": "Vinted-style path, e.g. Women > Clothing > Coats & jackets > Blazers",
  "size": "as on the tag, plus AU equivalent if the tag uses another system",
  "condition": "",
  "colours": ["up to two"],
  "material": "",
  "parcel_size": "",
  "price": 0,
  "price_low": 0,
  "price_high": 0,
  "price_reason": "one short sentence",
  "flaws": ["list, or empty"],
  "photo_roles": ["product", "tag"],
  "hero_index": 0,
  "check_with_seller": ["things you could not tell from the photos, or empty"]
}}"""


def _extract_json(text):
    match = re.search(r"\{.*\}", text, re.S)
    if not match:
        raise ValueError("AI reply had no JSON in it")
    return json.loads(match.group(0))


def _ask_gemini(prompt, images):
    parts = [{"text": prompt}]
    for img in images:
        parts.append({"inline_data": {"mime_type": "image/jpeg",
                                      "data": base64.b64encode(img).decode()}})
    body = {"contents": [{"parts": parts}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.3}}
    models = [config.AI_MODEL] + [m for m in config.GEMINI_FALLBACKS if m != config.AI_MODEL]
    last_error = ""
    for model in models:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        r = requests.post(url, json=body, timeout=180,
                          headers={"x-goog-api-key": config.GEMINI_API_KEY})
        if r.status_code == 200:
            data = r.json()
            text = "".join(p.get("text", "") for p in data["candidates"][0]["content"]["parts"])
            return _extract_json(text)
        last_error = f"Gemini error {r.status_code} on {model}: {r.text[:300]}"
        # 404 = model retired, 429 = free-tier limit for that model: try the next one
        if r.status_code not in (404, 429):
            break
    raise RuntimeError(last_error)


def _ask_anthropic(prompt, images):
    content = [{"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                            "data": base64.b64encode(img).decode()}}
               for img in images]
    content.append({"type": "text", "text": prompt})
    r = requests.post("https://api.anthropic.com/v1/messages", timeout=180,
                      headers={"x-api-key": config.ANTHROPIC_API_KEY,
                               "anthropic-version": "2023-06-01",
                               "content-type": "application/json"},
                      json={"model": config.AI_MODEL, "max_tokens": 1500,
                            "messages": [{"role": "user", "content": content}]})
    if r.status_code != 200:
        raise RuntimeError(f"Anthropic error {r.status_code}: {r.text[:300]}")
    text = "".join(b.get("text", "") for b in r.json()["content"])
    return _extract_json(text)


def parse_min_price(note):
    """Pick up things like 'min 25', 'min $25', 'no less than 25', 'floor 25' from the note."""
    m = re.search(r"(?:min(?:imum)?|floor|no less than|at least)\s*\$?\s*(\d+(?:\.\d+)?)", note or "", re.I)
    return float(m.group(1)) if m else None


def parse_fixed_price(note):
    """'price 40' or '$40' on its own means: use exactly this price."""
    m = re.search(r"(?:^|\b)price\s*\$?\s*(\d+(?:\.\d+)?)", note or "", re.I)
    return float(m.group(1)) if m else None


def write_listing(small_images, note=""):
    prompt = PROMPT.format(note=(note or "").replace('"', "'"), price_style=config.PRICE_STYLE)
    if config.AI_PROVIDER == "anthropic":
        listing = _ask_anthropic(prompt, small_images)
    else:
        listing = _ask_gemini(prompt, small_images)

    # Apply the seller's price rules
    floor = max(config.MIN_PRICE, parse_min_price(note) or 0)
    fixed = parse_fixed_price(note)
    try:
        price = float(listing.get("price") or 0)
    except (TypeError, ValueError):
        price = 0
    if fixed:
        listing["price"] = round(fixed)
        listing["price_reason"] = "Your price."
    elif price < floor:
        listing["price"] = round(floor)
        listing["price_reason"] = (listing.get("price_reason", "") +
                                   f" Raised to your minimum of ${floor:.0f}.").strip()
    else:
        listing["price"] = round(price)

    listing["title"] = (listing.get("title") or "").strip()[:100]
    n = len(small_images)
    roles = list(listing.get("photo_roles") or [])
    listing["photo_roles"] = (roles + ["product"] * n)[:n]
    try:
        listing["hero_index"] = int(listing.get("hero_index", 0))
    except (TypeError, ValueError):
        listing["hero_index"] = 0
    return listing
