#!/usr/bin/env python3
"""
Copper Ore Mining & Smelting Automation Script
-----------------------------------------------
Usage from CLI:
    python3 copper.py [character_name] [bars_to_smelt]
Example:
    python3 copper.py boya 5

Usage as Python module:
    from copper import copper
    copper("boya", bars=5)
"""

import sys
from typing import Optional
from wrapper import (
    get_character,
    get_info,
    gather_resource,
    craft_item,
    deposit_bank_items
)

# ==========================================
# CONFIGURATION DEFAULTS
# ==========================================
DEFAULT_CHARACTER = "chogi"  # Fallback character if not specified
BARS_TO_SMELT = 5           # Default bars
ORE_PER_BAR = 10             # Copper Bar recipe requires 10 Copper Ore

# CLI argument overrides
CHARACTER_NAME = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("-") else DEFAULT_CHARACTER
CLI_BARS = int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2].isdigit() else BARS_TO_SMELT


def get_item_quantity(char_info: dict, item_code: str) -> int:
    """Helper to count how many items of a given code are in inventory."""
    inventory = char_info.get("inventory", [])
    total = 0
    for slot in inventory:
        if slot.get("code") == item_code:
            total += slot.get("quantity", 0)
    return total


def copper(name: Optional[str] = None, bars: Optional[int] = None):
    """
    Mines copper ore in optimal batches upfront, smelts them into Copper Bars,
    and deposits the bars into the bank when finished.

    Args:
        name (str, optional): Character name (e.g. 'boya', 'chogi'). Defaults to CLI arg or 'chogi'.
        bars (int, optional): Number of Copper Bars to craft. Defaults to CLI arg or 5.
    """
    char_name = name or CHARACTER_NAME
    target_bars = bars if bars is not None else CLI_BARS
    total_ore_needed = target_bars * ORE_PER_BAR

    print("=" * 60)
    print(f"Starting Copper Mining & Smelting for '{char_name}' ({target_bars} Bars = {total_ore_needed} Copper Ore)")
    print("=" * 60)
    get_info(char_name)

    # Step 1: Check current inventory for existing copper ore
    char_info = get_character(char_name)
    current_ore = get_item_quantity(char_info, "copper_ore")
    print(f"Current Copper Ore in inventory: {current_ore}/{total_ore_needed}")

    # Step 2: Optimal Pathing - Mine all needed copper ore UP FRONT on the copper tile
    if current_ore < total_ore_needed:
        ore_to_mine = total_ore_needed - current_ore
        print(f"\nPhase 1: Mining {ore_to_mine} Copper Ore at the resource tile...")

        first_gather = True
        while current_ore < total_ore_needed:
            print(f"[{char_name}] Mining... (Progress: {current_ore}/{total_ore_needed} ore)")
            
            # Gather resource (auto_move=True only needed for 1st action)
            gather_resource("copper", count=1, auto_move=first_gather, name=char_name)
            first_gather = False

            char_info = get_character(char_name)
            current_ore = get_item_quantity(char_info, "copper_ore")

    print(f"\nPhase 1 Complete! Total Copper Ore in inventory: {current_ore}")

    # Step 3: Optimal Pathing - Move to Forge/Mining Workshop ONCE & smelt all bars at once
    bars_possible = current_ore // ORE_PER_BAR
    if bars_possible > 0:
        print(f"\nPhase 2: Moving to Mining Forge & smelting {bars_possible}x Copper Bar(s)...")
        craft_item("copper bar", quantity=bars_possible, auto_move=True, name=char_name)
    else:
        print("Not enough Copper Ore to smelt any bars.")

    # Step 4: Bank Deposit Phase upon completion
    print("\n" + "=" * 60)
    print(f"Depositing remaining inventory items into Bank for '{char_name}'...")
    deposit_bank_items(name=char_name, auto_move=True)

    print("=" * 60)
    print(f"Completed Copper Automation for '{char_name}'!")
    get_info(char_name)
    print("=" * 60)


run_copper_automation = copper  # Alias for backwards compatibility


if __name__ == "__main__":
    copper()
