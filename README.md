# Vinted listing bot

Send photos of a piece of clothing (including the tag) to your own Telegram bot. A few minutes later it sends back:

- **cleaned photos**: background removed, item centred on a plain off-white backdrop, brightened evenly so colours stay true. Tag and close-up photos are only brightened, never cut out, so buyers see them exactly as they are.
- **the full listing**: title, description, category, brand, size, condition, colour, material, parcel size and a **suggested price in AUD**. Each part is in a box you can tap to copy.
- **sale alerts**: when Vinted emails you about a sale, offer or message, the bot forwards it to Telegram.

Posting is the only manual step. Save the photos, open Vinted, paste the text and post. It takes about a minute. The bot doesn't log into Vinted for you, because Vinted doesn't allow automated tools and accounts that use them can be banned.

It runs free on GitHub and checks for new messages about every 5 minutes.

---

## One-off setup (about 20 minutes)

### 1. Create your Telegram bot
1. In Telegram, search for **@BotFather** and open the chat.
2. Send `/newbot`, choose a name (e.g. *Ash Resale*) and a username ending in `bot` (e.g. `ash_resale_bot`).
3. BotFather replies with a **token** that looks like `123456789:AAH...`. Keep it private.

### 2. Get a free AI key (it reads the tag, writes the listing and sets the price)
1. Go to **https://aistudio.google.com**, sign in with Google and click **Get API key → Create API key**.
2. Copy the key.

On Google's free tier, Google may use what you send to improve its products. Here that is only photos of clothes and tags. If you'd rather it didn't, see *Using Claude instead* below.

### 3. Put the code on GitHub
1. Create a **new repository** on GitHub, for example `vinted-bot`, and set it to **Public**.
   *Why public?* Public repositories get unlimited free GitHub Actions minutes. A private one would run out of free minutes running every 5 minutes. Your keys stay hidden in GitHub Secrets, and the bot's logs only print counts such as "1 item", never your photos or listings.
2. Click **uploading an existing file** and drag in everything from this folder, including the hidden `.github` folder. (On a Mac, press Cmd + Shift + . in Finder to show hidden folders.) Then click **Commit changes**.

### 4. Add your keys as Secrets
In the repository, go to **Settings → Secrets and variables → Actions → New repository secret** and add:

| Name | Value |
|---|---|
| `TELEGRAM_TOKEN` | the token from BotFather |
| `GEMINI_API_KEY` | the key from Google AI Studio |

### 5. Link the bot to your Telegram account (so only you can use it)
1. Open your bot in Telegram and send `/start`.
2. On GitHub, go to **Actions → resale-bot → Run workflow**. If Actions asks you to enable workflows, click the button to enable them first.
3. Within a minute the bot replies with **your chat ID**, a number.
4. Add it as another secret: `TELEGRAM_CHAT_ID`.
5. Send `/start` again and press **Run workflow** again. You should get the instructions message. Setup is complete.

### 6. (Optional) Sale alerts from Gmail
Vinted already sends app notifications. This step also sends them to Telegram.
1. Make sure the email address on your Vinted account is your Gmail and that Vinted email notifications are turned on (Vinted app → Profile → Settings → Notifications).
2. Turn on **2-Step Verification** for your Google account if it isn't already on.
3. Go to **https://myaccount.google.com/apppasswords**, create an app password named `vinted bot` and copy the 16-letter password.
4. Add two more secrets: `GMAIL_ADDRESS` (your Gmail address) and `GMAIL_APP_PASSWORD` (the 16 letters).

The bot only looks at emails **from Vinted**. It doesn't mark them as read. It adds a Gmail label called `resale-bot-seen` so it never alerts you twice about the same email. You can remove this access at any time by deleting the app password.

---

## Day-to-day use

1. Lay the item flat or hang it up against a background that contrasts with it (a dark item on a light sheet, or the reverse). Take 2–5 photos: the whole front, the back, the tag and any flaws.
2. Send them all to the bot **together**. Add a note if you like:
   - `worn twice, small mark on left cuff` (gets mentioned in the description)
   - `min 25` (never price below $25)
   - `price 40` (use exactly $40)
3. Wait a few minutes. Save the photos it sends back, then copy the title, description and price into Vinted.
4. Read the **⚠️ flaws** and **❓ please check** lines before you post. You are responsible for the listing being accurate.

Sending several items in a row? Send `/next` between them, or wait about a minute between items.

---

## Optional settings
Add these under **Settings → Secrets and variables → Actions → Variables** (not Secrets):

| Variable | What it does | Default |
|---|---|---|
| `MIN_PRICE` | Lowest price it will ever suggest (AUD) | `8` |
| `PRICE_STYLE` | `sell fast`, `balanced` or `max profit` | `sell fast` |
| `AI_MODEL` | Which AI model to use | `gemini-3.5-flash` |

### Using Claude instead of Gemini
Add the variable `AI_PROVIDER` = `anthropic` and the secret `ANTHROPIC_API_KEY`. This uses the paid Anthropic API, which costs roughly a cent or two per item.

---

## Good to know
- **Timing:** GitHub runs the check every 5 minutes, but it is sometimes 5–15 minutes late at busy times. After you send photos, the bot also waits 45 seconds in case more photos are still arriving.
- **Photo cut-outs** work best when the item stands out from the background. If a cut-out fails, the bot keeps your original photo and only brightens it.
- **Prices** are the AI's estimate from the brand and condition, not live Vinted data. For anything valuable, search Vinted for the same item before you post.
- **It keeps running on its own.** Once a month it makes a tiny "heartbeat" commit so GitHub doesn't pause it for inactivity.
- **To pause the bot:** Actions → resale-bot → ⋯ → Disable workflow.

## Files
```
bot/listings.py   reads your Telegram messages, groups photos into items, replies with listings
bot/images.py     photo clean-up (background removal, brightness, 4:5 framing)
bot/ai.py         reads the tag and photos, writes the listing, applies your price rules
bot/mail.py       Gmail to Telegram sale alerts
bot/peek.py       quick check so the heavy photo tools only install when there is work to do
.github/workflows/resale-bot.yml   the every-5-minutes schedule
```
