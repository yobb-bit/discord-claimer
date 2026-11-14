import os, re, random, asyncio
from datetime import datetime
import discord

TOKEN = os.environ["DISCORD_TOKEN"]
GUILD_ID = int(os.environ["GUILD_ID"])
CHANNEL_IDS = {int(x) for x in os.environ["CHANNEL_IDS"].split(",")}
BOT_ONLY = True
MIN_PAYOUT = float(os.environ.get("MIN_PAYOUT", "3.0"))
MAX_PAYOUT = float(os.environ.get("MAX_PAYOUT", "999999.0"))
CLICK_DELAY_MIN = float(os.environ.get("CLICK_DELAY_MIN", "2.0"))
CLICK_DELAY_MAX = float(os.environ.get("CLICK_DELAY_MAX", "5.0"))
CODE_DELAY_MIN = float(os.environ.get("CODE_DELAY_MIN", "1.0"))
CODE_DELAY_MAX = float(os.environ.get("CODE_DELAY_MAX", "3.0"))
FORCE_CLAIM_ITEMS = {}
for x in os.environ.get("FORCE_CLAIM_ITEMS", "").split(","):
    x = x.strip().lower()
    if not x:
        continue
    if ":" in x:
        name, qty = x.split(":", 1)
        try:
            FORCE_CLAIM_ITEMS[name.strip()] = int(qty.strip())
        except ValueError:
            FORCE_CLAIM_ITEMS[name.strip()] = 999999
    else:
        FORCE_CLAIM_ITEMS[x] = 999999
IGNORE_UNLESS_INCLUDED_CHANNELS = set()
for ch in os.environ.get("CHANNEL_IDS", "").split(","):
    ch = ch.strip()
    if ch:
        val = os.environ.get(f"IGNORE_UNLESS_INCLUDED_{ch}", "False")
        if val.lower() == "true":
            IGNORE_UNLESS_INCLUDED_CHANNELS.add(int(ch))
AUTO_CODE = os.environ.get("AUTO_CODE", "true").lower() == "true"
CLIPBOARD_CODES = os.environ.get("CLIPBOARD_CODES", "true").lower() == "true"
clicked = set()


def log(msg):
    print(f"[{datetime.now().isoformat(timespec='milliseconds')}] {msg}", flush=True)


def get_payout(message):
    parts = []
    for e in message.embeds:
        parts += [e.title or "", e.description or ""]
        for f in e.fields:
            parts += [f.name or "", f.value or ""]
    m = re.search(r"Payout\s*\$?\s*([\d,]+\.?\d*)", " ".join(parts), re.I)
    return float(m.group(1).replace(",", "")) if m else None


def get_items(message):
    """Extract (item_name, qty) pairs from embed description lines like '2x ItemName ($X.XX)'."""
    items = []
    for e in message.embeds:
        # Check description lines
        desc = e.description or ""
        for line in desc.split("\n"):
            m = re.match(r"\s*(\d+)x\s+(.+?)\s+\(\$", line, re.I)
            if m:
                items.append((m.group(2).strip().lower(), int(m.group(1))))
        # Also check field values (StockMe puts items in fields)
        for f in e.fields:
            for line in (f.value or "").split("\n"):
                m = re.match(r"\s*(\d+)x\s+(.+?)\s+\(\$", line, re.I)
                if m:
                    items.append((m.group(2).strip().lower(), int(m.group(1))))
    return items


def get_code(message):
    """Extract code from 'Enter code X' message (content or embed fields)."""
    # Collect all text sources: message content + embed fields
    texts = []
    if message.content:
        texts.append(message.content)
    for e in message.embeds:
        if e.title:
            texts.append(e.title)
        if e.description:
            texts.append(e.description)
        for f in e.fields:
            if f.name:
                texts.append(f.name)
            if f.value:
                texts.append(f.value)

    for text in texts:
        # Strip Discord markdown
        cleaned = text.replace("**", "").replace("*", "").replace("__", "").replace("_", "").replace("~~", "")
        # Match: "Enter code 38", "Enter code: 38", "Enter code - 38", "Enter code 38.", etc.
        m = re.search(r"Enter\s+code\s*[:#-]?\s*(\d+)", cleaned, re.I)
        if m:
            return m.group(1)

    return None


def copy_to_clipboard(text):
    """Copy text to macOS clipboard using pbcopy."""
    import subprocess
    try:
        proc = subprocess.Popen(['pbcopy'], stdin=subprocess.PIPE)
        proc.communicate(input=text.encode(), timeout=5)
        return True
    except Exception as e:
        log(f"CLIPBOARD error: {e}")
        return False


def extract_2digit_code(message):
    """Find any standalone 2-digit number in message content or embeds."""
    texts = []
    if message.content:
        texts.append(message.content)
    for e in message.embeds:
        if e.title:
            texts.append(e.title)
        if e.description:
            texts.append(e.description)
        for f in e.fields:
            if f.name:
                texts.append(f.name)
            if f.value:
                texts.append(f.value)
    for text in texts:
        cleaned = text.replace("**", "").replace("*", "").replace("__", "").replace("_", "").replace("~~", "")
        m = re.search(r"\b(\d{2})\b", cleaned)
        if m:
            return m.group(1)
    return None


class Claimer(discord.Client):
    def __init__(self):
        super().__init__()

    async def on_ready(self):
        log(f"logged in as {self.user}, watching {len(CHANNEL_IDS)} channels")

    async def on_socket_response(self, msg):
        t = msg.get('t')
        if t in ('INTERACTION_MODAL_CREATE', 'INTERACTION_CREATE', 'INTERACTION_SUCCESS'):
            d = msg.get('d', {})
            log(f"RAW EVENT {t}: id={d.get('id')} type={d.get('type')} guild={d.get('guild_id')} channel={d.get('channel_id')}")

    async def on_message(self, message):
        if message.guild is None or message.guild.id != GUILD_ID:
            return
        if message.channel.id not in CHANNEL_IDS:
            return
        if BOT_ONLY and not message.author.bot:
            return

        # DEBUG: log every bot message
        log(f"DEBUG bot_msg id={message.id} content={message.content!r} embeds={[ (e.title or '', e.description or '', [(f.name or '', f.value or '') for f in e.fields]) for e in message.embeds]}")

        # Handle "Too late / already claimed"
        content_lower = (message.content or "").lower()
        if "too late" in content_lower or "already claimed" in content_lower:
            log(f"Too late / already claimed — moving on")
            return

        # Auto-copy any 2-digit code to clipboard (option 2: manual entry)
        if CLIPBOARD_CODES:
            clip_code = extract_2digit_code(message)
            if clip_code:
                copy_to_clipboard(clip_code)
                log(f"CLIPBOARD copied code {clip_code} from msg={message.id}")

        # Handle "Enter code X" messages — auto-fill and submit the code (option 1: auto)
        code = get_code(message)
        if code and AUTO_CODE:
            log(f"Got code {code} for msg={message.id}")
            code_delay = random.uniform(CODE_DELAY_MIN, CODE_DELAY_MAX)
            log(f"delaying {code_delay:.2f}s before code entry msg={message.id}")
            await asyncio.sleep(code_delay)
            for row in message.components:
                for comp in row.children:
                    if not isinstance(comp, discord.Button):
                        continue
                    log(f"saw button label={comp.label!r} disabled={comp.disabled} id={comp.custom_id}")
                    if comp.url or comp.disabled:
                        continue
                    if "enter code" not in (comp.label or "").lower():
                        log(f"Ignored button label={comp.label!r} msg={message.id} (not an enter code button)")
                        continue
                    try:
                        # Start waiting for modal BEFORE clicking, so we don't miss the event
                        modal_task = asyncio.create_task(
                            self.wait_for('modal', timeout=5.0)
                        )
                        await asyncio.sleep(0.05)  # let the listener register
                        try:
                            interaction = await asyncio.wait_for(comp.click(), timeout=3.0)
                            log(f"Clicking Enter code button... result type={type(interaction).__name__}")
                        except Exception:
                            log(f"comp.click() failed — waiting for modal independently")
                            interaction = None
                        # Wait briefly for Discord to dispatch the modal
                        await asyncio.sleep(0.3)
                        modal = getattr(interaction, 'modal', None) if interaction else None
                        if modal is None:
                            try:
                                modal = await asyncio.wait_for(modal_task, timeout=3.0)
                            except (asyncio.TimeoutError, Exception):
                                log(f"Modal not received for msg={message.id} — enter code manually (code in clipboard)")
                                return
                        log(f"Modal received: title={getattr(modal, 'title', '?')!r}")
                        # Fill any text inputs in the modal with the code
                        filled = False
                        for m_row in modal.components:
                            for m_comp in m_row.children:
                                if hasattr(m_comp, "value"):
                                    m_comp.value = code
                                    filled = True
                                    log(f"Found text input: label={getattr(m_comp, 'label', '?')!r} filled code {code}")
                        if filled:
                            log(f"Submitting modal...")
                            await asyncio.wait_for(modal.submit(), timeout=5.0)
                            log(f"SUBMITTED code {code} for msg={message.id}")
                        else:
                            log(f"No text input found in modal for msg={message.id}")
                    except asyncio.TimeoutError:
                        log(f"FAILED code submit msg={message.id} error=timeout — enter manually (code in clipboard)")
                    except Exception as e:
                        log(f"FAILED code submit msg={message.id} error={type(e).__name__}: {e} — enter manually (code in clipboard)")
            return

        # Handle offer messages with claim buttons
        if message.id in clicked:
            return
        for row in message.components:
            for comp in row.children:
                if not isinstance(comp, discord.Button):
                    continue
                log(f"saw button label={comp.label!r} disabled={comp.disabled} id={comp.custom_id}")
                if comp.url or comp.disabled:
                    continue
                if "claim" not in (comp.label or "").lower():
                    log(f"Ignored button label={comp.label!r} msg={message.id} (not a claim button)")
                    continue
                payout = get_payout(message)

                # Check if message channel is on ignore-unless-included list
                if message.channel.id in IGNORE_UNLESS_INCLUDED_CHANNELS:
                    items = get_items(message)
                    if items:
                        all_included = all(
                            name in FORCE_CLAIM_ITEMS and offer_qty <= FORCE_CLAIM_ITEMS[name]
                            for name, offer_qty in items
                        )
                        if not all_included:
                            log(f"IGNORE_UNLESS_INCLUDED skip msg={message.id} items={items} (not in FORCE_CLAIM_ITEMS)")
                            continue

                # Check if message contains any force-claim item (bypasses min payout)
                force_claim_item = False
                items = get_items(message)
                if items and FORCE_CLAIM_ITEMS:
                    force_claim_item = all(
                        name in FORCE_CLAIM_ITEMS and offer_qty <= FORCE_CLAIM_ITEMS[name]
                        for name, offer_qty in items
                    )

                if payout is not None and not force_claim_item and payout < MIN_PAYOUT:
                    log(f"skip msg={message.id}, payout ${payout} < ${MIN_PAYOUT}")
                    continue
                if force_claim_item:
                    log(f"FORCE_CLAIM claimed despite low payout msg={message.id} payout={payout}")
                if payout is not None and payout > MAX_PAYOUT:
                    log(f"skip msg={message.id}, payout ${payout} > ${MAX_PAYOUT}")
                    continue
                clicked.add(message.id)
                delay = random.uniform(CLICK_DELAY_MIN, CLICK_DELAY_MAX)
                log(f"delaying {delay:.2f}s before click msg={message.id}")
                await asyncio.sleep(delay)
                try:
                    await comp.click()
                    log(f"SUCCESS clicked msg={message.id} payout={payout}")
                    if AUTO_CODE:
                        log(f"Waiting for code entry for msg={message.id}")
                except discord.HTTPException as e:
                    log(f"FAILED click msg={message.id} error={e}")
                break


if __name__ == "__main__":
    client = Claimer()
    client.run(TOKEN)