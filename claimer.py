import os, re, random, asyncio, json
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

# Per-account inventory: {"account1": {"item_name": qty, ...}, ...}
# This is the SOURCE OF TRUTH — only items in here with qty > 0 can be claimed
ACCOUNT_INVENTORY = {}
try:
    ACCOUNT_INVENTORY = json.loads(os.environ.get("ACCOUNT_INVENTORY", "{}"))
    ACCOUNT_INVENTORY = {
        acc: {k.lower(): v for k, v in items.items()}
        for acc, items in ACCOUNT_INVENTORY.items()
    }
except json.JSONDecodeError:
    ACCOUNT_INVENTORY = {}

# Item -> Account mapping: {"item_name (lower)": ["account1", "account2", ...]}
# Can map to multiple accounts for split fulfillment
ITEM_ACCOUNT_MAP = {}
try:
    raw_map = json.loads(os.environ.get("ITEM_ACCOUNT_MAP", "{}"))
    # Normalize: ensure values are lists
    ITEM_ACCOUNT_MAP = {}
    for k, v in raw_map.items():
        k_lower = k.lower()
        if isinstance(v, list):
            ITEM_ACCOUNT_MAP[k_lower] = v
        else:
            ITEM_ACCOUNT_MAP[k_lower] = [v]  # backward compat: single account -> list
except json.JSONDecodeError:
    ITEM_ACCOUNT_MAP = {}

# Derived: total claimable qty per item across ALL mapped accounts
CLAIMABLE_ITEMS = {}
for item, accounts in ITEM_ACCOUNT_MAP.items():
    total = 0
    for acc in accounts:
        total += ACCOUNT_INVENTORY.get(acc, {}).get(item, 0)
    if total > 0:
        CLAIMABLE_ITEMS[item] = total

# Fallback: FORCE_CLAIM_ITEMS (only used if ACCOUNT_INVENTORY is empty)
FORCE_CLAIM_ITEMS = {}
if not CLAIMABLE_ITEMS:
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

# Which item list to use for claim decisions
ACTIVE_CLAIM_ITEMS = CLAIMABLE_ITEMS if CLAIMABLE_ITEMS else FORCE_CLAIM_ITEMS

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
# pending_claims: {msg_id: {"item": name, "qty": int, "fulfillment_plan": [{"account": str, "qty": int}, ...], "payout": float}}
pending_claims = {}
channel_stats = {}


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
        desc = e.description or ""
        for line in desc.split("\n"):
            m = re.match(r"\s*(\d+)x\s+(.+?)\s+\$\(", line, re.I)
            if m:
                items.append((m.group(2).strip().lower(), int(m.group(1))))
        for f in e.fields:
            for line in (f.value or "").split("\n"):
                m = re.match(r"\s*(\d+)x\s+(.+?)\s+\$\(", line, re.I)
                if m:
                    items.append((m.group(2).strip().lower(), int(m.group(1))))
    return items


def get_code(message):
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
        m = re.search(r"Enter\s+code\s*[:#-]?\s*(\d+)", cleaned, re.I)
        if m:
            return m.group(1)
    return None


def copy_to_clipboard(text):
    import subprocess
    try:
        proc = subprocess.Popen(['pbcopy'], stdin=subprocess.PIPE)
        proc.communicate(input=text.encode(), timeout=5)
        return True
    except Exception as e:
        log(f"CLIPBOARD error: {e}")
        return False


def extract_2digit_code(message):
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


def build_fulfillment_plan(item_name: str, needed_qty: int):
    """
    Build a fulfillment plan across multiple accounts.
    Returns list of {"account": str, "qty": int} or None if cannot fulfill.
    Uses accounts in ITEM_ACCOUNT_MAP order, taking from each until needed_qty met.
    """
    item_lower = item_name.lower()
    accounts = ITEM_ACCOUNT_MAP.get(item_lower, [])
    if not accounts:
        return None
    
    plan = []
    remaining = needed_qty
    for acc in accounts:
        if remaining <= 0:
            break
        available = ACCOUNT_INVENTORY.get(acc, {}).get(item_lower, 0)
        if available > 0:
            take = min(available, remaining)
            plan.append({"account": acc, "qty": take})
            remaining -= take
    
    if remaining > 0:
        return None  # Cannot fulfill full quantity
    return plan


def execute_fulfillment_plan(plan: list):
    """Decrement inventory for each account in the fulfillment plan."""
    for entry in plan:
        acc = entry["account"]
        item = entry["item"]
        qty = entry["qty"]
        item_lower = item.lower()
        if acc in ACCOUNT_INVENTORY and item_lower in ACCOUNT_INVENTORY[acc]:
            ACCOUNT_INVENTORY[acc][item_lower] = max(0, ACCOUNT_INVENTORY[acc][item_lower] - qty)
            log(f"DECREMENTED {acc}: {item} now {ACCOUNT_INVENTORY[acc][item_lower]}")
    save_inventory_to_env()


def save_inventory_to_env():
    env_path = os.path.join(os.path.dirname(__file__), ".env")
    try:
        with open(env_path, "r") as f:
            lines = f.readlines()
    except FileNotFoundError:
        lines = []
    lines = [l for l in lines if not l.startswith("ACCOUNT_INVENTORY=")]
    inventory_json = json.dumps(ACCOUNT_INVENTORY)
    lines.append(f"ACCOUNT_INVENTORY={inventory_json}\n")
    with open(env_path, "w") as f:
        f.writelines(lines)


def update_channel_stats(channel_id: int, stat: str, payout: float = 0.0):
    if channel_id not in channel_stats:
        channel_stats[channel_id] = {"offers_seen": 0, "claimed": 0, "failed": 0, "too_late": 0, "total_payout": 0.0}
    if stat in channel_stats[channel_id]:
        channel_stats[channel_id][stat] += 1
    if stat == "claimed" and payout:
        channel_stats[channel_id]["total_payout"] += payout


class Claimer(discord.Client):
    def __init__(self):
        super().__init__()

    async def on_ready(self):
        log(f"logged in as {self.user}, watching {len(CHANNEL_IDS)} channels")
        if ACCOUNT_INVENTORY:
            total_items = sum(len(items) for items in ACCOUNT_INVENTORY.values())
            log(f"Loaded inventory: {len(ACCOUNT_INVENTORY)} accounts, {total_items} items")
            # Show claimable items with total qty across accounts
            claimable_str = ", ".join(f"{k}({v})" for k, v in sorted(CLAIMABLE_ITEMS.items())) or "none"
            log(f"Claimable items: {claimable_str}")
        if ITEM_ACCOUNT_MAP:
            log(f"Loaded item->account mapping for {len(ITEM_ACCOUNT_MAP)} items")
        if not ACCOUNT_INVENTORY and FORCE_CLAIM_ITEMS:
            log(f"FALLBACK MODE: using FORCE_CLAIM_ITEMS ({len(FORCE_CLAIM_ITEMS)} items)")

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

        log(f"DEBUG bot_msg id={message.id} content={message.content!r} embeds={[ (e.title or '', e.description or '', [(f.name or '', f.value or '') for f in e.fields]) for e in message.embeds]}")

        if message.embeds:
            update_channel_stats(message.channel.id, "offers_seen")

        content_lower = (message.content or "").lower()
        if "too late" in content_lower or "already claimed" in content_lower:
            log(f"Too late / already claimed — moving on")
            update_channel_stats(message.channel.id, "too_late")
            if message.id in pending_claims:
                del pending_claims[message.id]
            return

        if CLIPBOARD_CODES:
            clip_code = extract_2digit_code(message)
            if clip_code:
                copy_to_clipboard(clip_code)
                log(f"CLIPBOARD copied code {clip_code} from msg={message.id}")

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
                        modal_task = asyncio.create_task(self.wait_for('modal', timeout=5.0))
                        await asyncio.sleep(0.05)
                        try:
                            await asyncio.wait_for(comp.click(), timeout=2.0)
                        except asyncio.TimeoutError:
                            log("comp.click() timed out (expected for self-bot) — waiting for modal")
                        try:
                            modal = await asyncio.wait_for(modal_task, timeout=3.0)
                        except asyncio.TimeoutError:
                            log(f"Modal not received for msg={message.id} — enter manually (code in clipboard)")
                            return
                        log(f"Modal received: title={getattr(modal, 'title', '?')!r}")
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

        if message.content and "Claimed! Your ticket opens when the buyer is ready" in message.content:
            log(f"CLAIM CONFIRMED msg={message.id}")
            if message.id in pending_claims:
                claim = pending_claims.pop(message.id)
                item = claim.get("item")
                fulfillment_plan = claim.get("fulfillment_plan", [])
                payout = claim.get("payout")
                if fulfillment_plan:
                    execute_fulfillment_plan([{"account": p["account"], "item": item, "qty": p["qty"]} for p in fulfillment_plan])
                    update_channel_stats(message.channel.id, "claimed", payout or 0.0)
                    accounts_str = ", ".join(f"{p['account']}x{p['qty']}" for p in fulfillment_plan)
                    log(f"DELIVERY READY: {item} x{sum(p['qty'] for p in fulfillment_plan)} from [{accounts_str}] (payout: ${payout})")
            else:
                log(f"Claim confirmed but no pending claim tracked for msg={message.id}")
            return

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

                # IGNORE_UNLESS_INCLUDED: all items in offer must be in ACTIVE_CLAIM_ITEMS with sufficient total qty
                if message.channel.id in IGNORE_UNLESS_INCLUDED_CHANNELS:
                    items = get_items(message)
                    if items:
                        all_included = all(
                            name in ACTIVE_CLAIM_ITEMS and offer_qty <= ACTIVE_CLAIM_ITEMS[name]
                            for name, offer_qty in items
                        )
                        if not all_included:
                            log(f"IGNORE_UNLESS_INCLUDED skip msg={message.id} items={items} (not in claimable items)")
                            continue

                # Check if we can fulfill this offer from inventory (possibly split across accounts)
                items = get_items(message)
                matched_item = None
                matched_qty = 0
                fulfillment_plan = None
                can_fulfill_offer = False
                
                if items and ACTIVE_CLAIM_ITEMS:
                    for name, offer_qty in items:
                        if name in ACTIVE_CLAIM_ITEMS and offer_qty <= ACTIVE_CLAIM_ITEMS[name]:
                            plan = build_fulfillment_plan(name, offer_qty)
                            if plan:
                                can_fulfill_offer = True
                                matched_item = name
                                matched_qty = offer_qty
                                fulfillment_plan = plan
                                break

                if payout is not None and not can_fulfill_offer and payout < MIN_PAYOUT:
                    log(f"skip msg={message.id}, payout ${payout} < ${MIN_PAYOUT}")
                    continue
                if can_fulfill_offer:
                    accounts_str = ", ".join(f"{p['account']}x{p['qty']}" for p in fulfillment_plan)
                    log(f"CLAIM matched inventory msg={message.id} payout={payout} item={matched_item} plan=[{accounts_str}]")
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
                    if can_fulfill_offer and matched_item and fulfillment_plan:
                        pending_claims[message.id] = {
                            "item": matched_item,
                            "qty": matched_qty,
                            "fulfillment_plan": fulfillment_plan,
                            "payout": payout
                        }
                    if AUTO_CODE:
                        log(f"Waiting for code entry for msg={message.id}")
                except discord.HTTPException as e:
                    log(f"FAILED click msg={message.id} error={e}")
                    update_channel_stats(message.channel.id, "failed")
                break


if __name__ == "__main__":
    client = Claimer()
    client.run(TOKEN)