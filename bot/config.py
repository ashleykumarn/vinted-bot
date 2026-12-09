"""Settings, read from environment variables (GitHub Secrets when running on GitHub)."""
import os


def env(name, default=""):
    value = os.environ.get(name, "")
    return value.strip() if value.strip() else default


# Telegram
TELEGRAM_TOKEN = env("TELEGRAM_TOKEN")
ALLOWED_CHAT_ID = env("TELEGRAM_CHAT_ID")  # only this chat can use the bot

# AI provider: "gemini" (free tier) or "anthropic"
AI_PROVIDER = env("AI_PROVIDER", "gemini").lower()
GEMINI_API_KEY = env("GEMINI_API_KEY")
ANTHROPIC_API_KEY = env("ANTHROPIC_API_KEY")
AI_MODEL = env("AI_MODEL", "gemini-3.5-flash" if AI_PROVIDER == "gemini" else "claude-haiku-5-5")
# tried in order if the model above is retired or unavailable on the free tier
GEMINI_FALLBACKS = ["gemini-3.6-flash", "gemini-3.5-flash-lite", "gemini-2.5-flash"]

# Pricing
MIN_PRICE = float(env("MIN_PRICE", "8"))          # never suggest below this (AUD)
PRICE_STYLE = env("PRICE_STYLE", "sell fast")     # "sell fast", "balanced" or "max profit"

# Photo look
BACKGROUND = env("PHOTO_BACKGROUND", "#F4F3F0")   # soft off-white
CANVAS_W, CANVAS_H = 1080, 1350                   # 4:5 portrait, suits Vinted's grid

# Sale alerts via Gmail (optional)
GMAIL_ADDRESS = env("GMAIL_ADDRESS")
GMAIL_APP_PASSWORD = env("GMAIL_APP_PASSWORD")
ALERT_KEYWORDS = [k.strip().lower() for k in env(
    "ALERT_KEYWORDS", "sold,bought,purchase,order,ship,label,offer,message,payment"
).split(",") if k.strip()]

# Wait this long after your last photo before building a listing,
# so all photos from one send are grouped together.
SETTLE_SECONDS = int(env("SETTLE_SECONDS", "45"))
