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
FORCE_CLAIM_ITEMS = {x.strip().lower() for x in os.environ.get("FORCE_CLAIM_ITEMS", "").split(",") if x.strip()}
AUTO_CODE = os.environ.get("AUTO_CODE", "true").lower() == "true"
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


def get_code(message):
    """Extract code from 'Enter code X' message (handles Discord markdown)."""
    content = message.content or ""
    # Strip Discord bold/italic markdown
    content = content.replace("**", "").replace("*", "").replace("__", "").replace("_", "")
    m = re.search(r"Enter code\s+(\d+)", content, re.I)
    return m.group(1) if m else None


class Claimer(discord.Client):
    async def on_ready(self):
        log(f"logged in as {self.user}, watching {len(CHANNEL_IDS)} channels")

    async def on_message(self, message):
        if message.guild is None or message.guild.id != GUILD_ID:
            return
        if message.channel.id not in CHANNEL_IDS:
            return
        if BOT_ONLY and not message.author.bot:
            return

        # Handle "Enter code X" messages — auto-fill and submit the code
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
                        modal = await comp.click()
                        # Fill any text inputs in the modal with the code
                        filled = False
                        for m_row in modal.components:
                            for m_comp in m_row.children:
                                if hasattr(m_comp, "value"):
                                    m_comp.value = code
                                    filled = True
                                    log(f"Filled text input with code {code}")
                        if filled:
                            await modal.submit()
                            log(f"SUBMITTED code {code} for msg={message.id}")
                        else:
                            log(f"No text input found in modal for msg={message.id}")
                    except Exception as e:
                        log(f"FAILED code submit msg={message.id} error={e}")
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

                # Check if message contains any force-claim item (bypasses min payout)
                force_claim_item = False
                for e in message.embeds:
                    text = f"{e.title or ''} {e.description or ''} " + " ".join(f"{f.name or ''} {f.value or ''}" for f in e.fields)
                    for item in FORCE_CLAIM_ITEMS:
                        if item and item in text.lower():
                            force_claim_item = True
                            break
                    if force_claim_item:
                        break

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