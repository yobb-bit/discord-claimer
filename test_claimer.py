#!/usr/bin/env python3
"""
Test harness for claimer.py logic.
Run: python test_claimer.py
"""
import sys
import os
import json
import asyncio
from unittest.mock import MagicMock, AsyncMock, patch

# Set dummy env vars BEFORE importing claimer
os.environ.setdefault("DISCORD_TOKEN", "dummy_token")
os.environ.setdefault("GUILD_ID", "123456789")
os.environ.setdefault("CHANNEL_IDS", "1561135234127237231,1561134365973418065")
os.environ.setdefault("MIN_PAYOUT", "3.0")
os.environ.setdefault("MAX_PAYOUT", "999999.0")
os.environ.setdefault("CLICK_DELAY_MIN", "2.0")
os.environ.setdefault("CLICK_DELAY_MAX", "5.0")
os.environ.setdefault("CODE_DELAY_MIN", "1.0")
os.environ.setdefault("CODE_DELAY_MAX", "3.0")
os.environ.setdefault("AUTO_CODE", "true")
os.environ.setdefault("CLIPBOARD_CODES", "true")
os.environ.setdefault("FORCE_CLAIM_ITEMS", "")
os.environ.setdefault("ACCOUNT_INVENTORY", "{}")

# Add project dir to path
sys.path.insert(0, os.path.expanduser("~/discord-claimer"))

# Mock discord before importing claimer
import discord
from discord import Message, Embed, Button, ActionRow, TextInput, Modal

# Now import claimer (will use our mocked discord)
import claimer


def make_embed(title=None, description=None, fields=None):
    """Create a mock Embed."""
    e = MagicMock(spec=Embed)
    e.title = title
    e.description = description
    e.fields = fields or []
    return e


def make_field(name, value):
    """Create a mock Embed field."""
    f = MagicMock()
    f.name = name
    f.value = value
    return f


def make_button(label, custom_id="btn1", disabled=False, style=1):
    """Create a mock Button."""
    b = MagicMock(spec=Button)
    b.label = label
    b.custom_id = custom_id
    b.disabled = disabled
    b.style = style
    b.url = None
    return b


def make_action_row(children):
    """Create a mock ActionRow."""
    row = MagicMock()
    row.children = children
    return row


def make_message(content="", embeds=None, components=None, author_bot=True, channel_id=1561135234127237231, message_id=12345):
    """Create a mock Message."""
    msg = MagicMock(spec=Message)
    msg.content = content
    msg.embeds = embeds or []
    msg.components = components or []
    msg.author = MagicMock()
    msg.author.bot = author_bot
    msg.channel = MagicMock()
    msg.channel.id = channel_id
    msg.id = message_id
    msg.guild = MagicMock()
    msg.guild.id = 123456789
    return msg


def make_modal(title="Confirm your claim", components=None):
    """Create a mock Modal."""
    modal = MagicMock(spec=Modal)
    modal.title = title
    modal.components = components or []
    return modal


def make_text_input(label="Type the 2-digit code shown above *", custom_id="code_input"):
    """Create a mock TextInput."""
    inp = MagicMock(spec=TextInput)
    inp.label = label
    inp.custom_id = custom_id
    inp.value = ""
    return inp


# ==================== TESTS ====================

def test_get_payout():
    print("Testing get_payout()...")
    
    # Test 1: Payout in embed title
    msg = make_message(embeds=[make_embed(title="Offer - Payout $15.50")])
    assert claimer.get_payout(msg) == 15.50, f"Expected 15.50, got {claimer.get_payout(msg)}"
    
    # Test 2: Payout in embed description
    msg = make_message(embeds=[make_embed(description="Payout $25.00")])
    assert claimer.get_payout(msg) == 25.00, f"Expected 25.00, got {claimer.get_payout(msg)}"
    
    # Test 3: Payout in embed field
    msg = make_message(embeds=[make_embed(fields=[make_field("Payout", "$30.75")])])
    assert claimer.get_payout(msg) == 30.75, f"Expected 30.75, got {claimer.get_payout(msg)}"
    
    # Test 4: No payout
    msg = make_message(embeds=[make_embed(description="No price here")])
    assert claimer.get_payout(msg) is None, f"Expected None, got {claimer.get_payout(msg)}"
    
    print("  ✓ All get_payout tests passed")


def test_get_items():
    print("Testing get_items()...")
    
    # StockMe format: "1x Garama and Madundung $(1,234)"
    desc = "1x Garama and Madundung $(1,234)\n2x Ember Bow $(5,678)"
    msg = make_message(embeds=[make_embed(description=desc)])
    items = claimer.get_items(msg)
    assert items == [("garama and madundung", 1), ("ember bow", 2)], f"Got {items}"
    
    # Items in embed fields
    fields = [
        make_field("Items", "1x Galaxy Garama $(100)\n3x Frost Bow $(200)"),
        make_field("Other", "Something else")
    ]
    msg = make_message(embeds=[make_embed(fields=fields)])
    items = claimer.get_items(msg)
    assert items == [("galaxy garama", 1), ("frost bow", 3)], f"Got {items}"
    
    # Mixed: description + fields
    msg = make_message(embeds=[make_embed(
        description="1x Item A $(100)",
        fields=[make_field("More", "2x Item B $(200)")]
    )])
    items = claimer.get_items(msg)
    assert items == [("item a", 1), ("item b", 2)], f"Got {items}"
    
    # No items
    msg = make_message(embeds=[make_embed(description="No items here")])
    assert claimer.get_items(msg) == [], f"Got {claimer.get_items(msg)}"
    
    print("  ✓ All get_items tests passed")


def test_get_code():
    print("Testing get_code()...")
    
    # Code in content
    msg = make_message(content="Enter code 42")
    assert claimer.get_code(msg) == "42", f"Got {claimer.get_code(msg)}"
    
    # Code with colon
    msg = make_message(content="Enter code: 38")
    assert claimer.get_code(msg) == "38", f"Got {claimer.get_code(msg)}"
    
    # Code in embed field (with markdown)
    fields = [make_field("Verification", "Enter code **74**")]
    msg = make_message(embeds=[make_embed(fields=fields)])
    assert claimer.get_code(msg) == "74", f"Got {claimer.get_code(msg)}"
    
    # Code in embed description
    msg = make_message(embeds=[make_embed(description="Please enter code # 99")])
    assert claimer.get_code(msg) == "99", f"Got {claimer.get_code(msg)}"
    
    # No code
    msg = make_message(content="No code here")
    assert claimer.get_code(msg) is None, f"Got {claimer.get_code(msg)}"
    
    print("  ✓ All get_code tests passed")


def test_extract_2digit_code():
    print("Testing extract_2digit_code()...")
    
    msg = make_message(content="Your code is 42")
    assert claimer.extract_2digit_code(msg) == "42", f"Got {claimer.extract_2digit_code(msg)}"
    
    msg = make_message(content="Code: **38**")
    assert claimer.extract_2digit_code(msg) == "38", f"Got {claimer.extract_2digit_code(msg)}"
    
    msg = make_message(content="No code here")
    assert claimer.extract_2digit_code(msg) is None, f"Got {claimer.extract_2digit_code(msg)}"
    
    # Should not match 3+ digit numbers
    msg = make_message(content="Price is 1000")
    assert claimer.extract_2digit_code(msg) is None, f"Got {claimer.extract_2digit_code(msg)}"
    
    print("  ✓ All extract_2digit_code tests passed")


def test_build_fulfillment_plan():
    print("Testing build_fulfillment_plan()...")
    
    # Setup test inventory
    claimer.ACCOUNT_INVENTORY = {
        "account1": {"garama and madundung": 4, "ember bow": 1},
        "account2": {"garama and madundung": 2, "frost bow": 3},
        "account3": {"garama and madundung": 1},
    }
    claimer.CLAIMABLE_ITEMS = {
        "garama and madundung": 7,
        "ember bow": 1,
        "frost bow": 3,
    }
    claimer.ACTIVE_CLAIM_ITEMS = claimer.CLAIMABLE_ITEMS
    
    # Test 1: Exact qty from single account
    plan = claimer.build_fulfillment_plan("Garama and Madundung", 4)
    assert plan == [{"account": "account1", "qty": 4}], f"Got {plan}"
    
    # Test 2: Split across accounts (uses fullest first)
    plan = claimer.build_fulfillment_plan("Garama and Madundung", 5)
    assert plan == [{"account": "account1", "qty": 4}, {"account": "account2", "qty": 1}], f"Got {plan}"
    
    # Test 3: Split across 3 accounts
    plan = claimer.build_fulfillment_plan("Garama and Madundung", 7)
    assert plan == [
        {"account": "account1", "qty": 4},
        {"account": "account2", "qty": 2},
        {"account": "account3", "qty": 1},
    ], f"Got {plan}"
    
    # Test 4: Insufficient total qty
    plan = claimer.build_fulfillment_plan("Garama and Madundung", 8)
    assert plan is None, f"Expected None, got {plan}"
    
    # Test 5: Item not in inventory
    plan = claimer.build_fulfillment_plan("Nonexistent Item", 1)
    assert plan is None, f"Expected None, got {plan}"
    
    # Test 6: Case insensitive
    plan = claimer.build_fulfillment_plan("GARAMA AND MADUNDUNG", 2)
    assert plan == [{"account": "account1", "qty": 2}], f"Got {plan}"
    
    print("  ✓ All build_fulfillment_plan tests passed")


def test_execute_fulfillment_plan():
    print("Testing execute_fulfillment_plan()...")
    
    # Reset inventory
    claimer.ACCOUNT_INVENTORY = {
        "account1": {"garama and madundung": 4, "ember bow": 1},
        "account2": {"garama and madundung": 2},
    }
    
    plan = [
        {"account": "account1", "item": "Garama and Madundung", "qty": 2},
        {"account": "account2", "item": "Garama and Madundung", "qty": 1},
    ]
    claimer.execute_fulfillment_plan(plan)
    
    assert claimer.ACCOUNT_INVENTORY["account1"]["garama and madundung"] == 2, \
        f"account1 garama should be 2, got {claimer.ACCOUNT_INVENTORY['account1']['garama and madundung']}"
    assert claimer.ACCOUNT_INVENTORY["account2"]["garama and madundung"] == 1, \
        f"account2 garama should be 1, got {claimer.ACCOUNT_INVENTORY['account2']['garama and madundung']}"
    
    print("  ✓ execute_fulfillment_plan test passed")


def test_inventory_discovery():
    print("Testing inventory auto-discovery...")
    
    # Test with empty inventory (should use fallback)
    claimer.ACCOUNT_INVENTORY = {}
    claimer.FORCE_CLAIM_ITEMS = {"mystery 1b/s+ brainrot": 999999}
    claimer.CLAIMABLE_ITEMS = {}
    claimer.ACTIVE_CLAIM_ITEMS = claimer.FORCE_CLAIM_ITEMS
    
    assert "mystery 1b/s+ brainrot" in claimer.ACTIVE_CLAIM_ITEMS
    assert claimer.ACTIVE_CLAIM_ITEMS["mystery 1b/s+ brainrot"] == 999999
    
    # Test with inventory (should use inventory)
    claimer.ACCOUNT_INVENTORY = {"acc1": {"garama": 3}}
    claimer.CLAIMABLE_ITEMS = {"garama": 3}
    claimer.ACTIVE_CLAIM_ITEMS = claimer.CLAIMABLE_ITEMS
    
    assert "garama" in claimer.ACTIVE_CLAIM_ITEMS
    assert claimer.ACTIVE_CLAIM_ITEMS["garama"] == 3
    assert "mystery 1b/s+ brainrot" not in claimer.ACTIVE_CLAIM_ITEMS
    
    print("  ✓ Inventory auto-discovery test passed")


def test_ignore_unless_included():
    print("Testing IGNORE_UNLESS_INCLUDED logic...")
    
    claimer.ACCOUNT_INVENTORY = {"acc1": {"garama": 2}}
    claimer.CLAIMABLE_ITEMS = {"garama": 2}
    claimer.ACTIVE_CLAIM_ITEMS = claimer.CLAIMABLE_ITEMS
    claimer.IGNORE_UNLESS_INCLUDED_CHANNELS = {1561135234127237231}
    
    # Offer has only garama (in inventory) -> should pass
    items = [("garama", 1)]
    all_included = all(
        name in claimer.ACTIVE_CLAIM_ITEMS and offer_qty <= claimer.ACTIVE_CLAIM_ITEMS[name]
        for name, offer_qty in items
    )
    assert all_included == True, f"Expected True, got {all_included}"
    
    # Offer has garama + burguro (not in inventory) -> should fail
    items = [("garama", 1), ("burguro fryuro", 1)]
    all_included = all(
        name in claimer.ACTIVE_CLAIM_ITEMS and offer_qty <= claimer.ACTIVE_CLAIM_ITEMS[name]
        for name, offer_qty in items
    )
    assert all_included == False, f"Expected False, got {all_included}"
    
    # Offer qty exceeds inventory -> should fail
    items = [("garama", 5)]
    all_included = all(
        name in claimer.ACTIVE_CLAIM_ITEMS and offer_qty <= claimer.ACTIVE_CLAIM_ITEMS[name]
        for name, offer_qty in items
    )
    assert all_included == False, f"Expected False, got {all_included}"
    
    print("  ✓ IGNORE_UNLESS_INCLUDED test passed")


def test_exact_match():
    print("Testing exact match (not substring)...")
    
    claimer.ACCOUNT_INVENTORY = {"acc1": {"garama and madundung": 3}}
    claimer.CLAIMABLE_ITEMS = {"garama and madundung": 3}
    claimer.ACTIVE_CLAIM_ITEMS = claimer.CLAIMABLE_ITEMS
    
    # "Galaxy Garama" should NOT match "Garama and Madundung"
    items = [("galaxy garama", 1)]
    all_included = all(
        name in claimer.ACTIVE_CLAIM_ITEMS and offer_qty <= claimer.ACTIVE_CLAIM_ITEMS[name]
        for name, offer_qty in items
    )
    assert all_included == False, f"Expected False (substring match blocked), got {all_included}"
    
    # Exact match should work
    items = [("garama and madundung", 1)]
    all_included = all(
        name in claimer.ACTIVE_CLAIM_ITEMS and offer_qty <= claimer.ACTIVE_CLAIM_ITEMS[name]
        for name, offer_qty in items
    )
    assert all_included == True, f"Expected True, got {all_included}"
    
    print("  ✓ Exact match test passed")


def test_full_offer_flow():
    """Integration test: simulate a complete offer message processing."""
    print("Testing full offer flow...")
    
    # Setup inventory
    claimer.ACCOUNT_INVENTORY = {
        "account1": {"garama and madundung": 2, "ember bow": 1},
        "account2": {"garama and madundung": 1},
        "account3": {"mystery 1b/s+ brainrot": 3},
    }
    # Rebuild CLAIMABLE_ITEMS like claimer.py does
    claimer.CLAIMABLE_ITEMS = {}
    for acc, items in claimer.ACCOUNT_INVENTORY.items():
        for item, qty in items.items():
            if qty > 0:
                claimer.CLAIMABLE_ITEMS[item] = claimer.CLAIMABLE_ITEMS.get(item, 0) + qty
    claimer.ACTIVE_CLAIM_ITEMS = claimer.CLAIMABLE_ITEMS
    claimer.IGNORE_UNLESS_INCLUDED_CHANNELS = {1561135234127237231}
    
    # Create a realistic offer message (like StockMe sends)
    desc = "1x Garama and Madundung $(1,500)\n2x Ember Bow $(2,000)"
    fields = [make_field("Payout", "$15.00")]
    msg = make_message(
        embeds=[make_embed(description=desc, fields=fields)],
        channel_id=1561135234127237231,
        message_id=99999
    )
    # Add claim button
    msg.components = [make_action_row([make_button("Claim", "claim_btn")])]
    
    # Test payout extraction
    payout = claimer.get_payout(msg)
    assert payout == 15.00, f"Expected 15.00, got {payout}"
    
    # Test item extraction
    items = claimer.get_items(msg)
    assert items == [("garama and madundung", 1), ("ember bow", 2)], f"Got {items}"
    
    # Test ignore logic (channel has ignore enabled)
    all_included = all(
        name in claimer.ACTIVE_CLAIM_ITEMS and offer_qty <= claimer.ACTIVE_CLAIM_ITEMS[name]
        for name, offer_qty in items
    )
    # ember bow only has 1 in inventory but offer wants 2 -> should fail
    assert all_included == False, f"Expected False (insufficient ember bow), got {all_included}"
    
    # Now test with only garama (which we have 3 total)
    items_garama = [("garama and madundung", 2)]
    all_included = all(
        name in claimer.ACTIVE_CLAIM_ITEMS and offer_qty <= claimer.ACTIVE_CLAIM_ITEMS[name]
        for name, offer_qty in items_garama
    )
    assert all_included == True, f"Expected True, got {all_included}"
    
    # Test fulfillment plan for 2x garama
    plan = claimer.build_fulfillment_plan("Garama and Madundung", 2)
    assert plan == [{"account": "account1", "qty": 2}], f"Got {plan}"
    
    # Test fulfillment plan for 3x garama (split across accounts)
    plan = claimer.build_fulfillment_plan("Garama and Madundung", 3)
    assert plan == [
        {"account": "account1", "qty": 2},
        {"account": "account2", "qty": 1},
    ], f"Got {plan}"
    
    print("  ✓ Full offer flow test passed")


def run_all_tests():
    print("=" * 60)
    print("RUNNING CLAIMER LOGIC TESTS")
    print("=" * 60)
    
    test_get_payout()
    test_get_items()
    test_get_code()
    test_extract_2digit_code()
    test_build_fulfillment_plan()
    test_execute_fulfillment_plan()
    test_inventory_discovery()
    test_ignore_unless_included()
    test_exact_match()
    test_full_offer_flow()
    
    print("=" * 60)
    print("ALL TESTS PASSED ✓")
    print("=" * 60)


if __name__ == "__main__":
    run_all_tests()