#!/usr/bin/env python3
"""
Chicken Farming & Cooking Automation Script
-------------------------------------------
Usage from CLI:
    python3 chickens.py [character_name] [loops]
Example:
    python3 chickens.py boya 5

Usage as Python module:
    from chickens import chickens
    chickens("boya", loops=5)
"""

import sys
from typing import Optional
from wrapper import (
    get_character,
    get_info,
    fight_monster,
    craft_item,
    heal_character,
    deposit_bank_items
)

# ==========================================
# CONFIGURATION DEFAULTS
# ==========================================
DEFAULT_CHARACTER = "baji"  # Fallback character if not specified
LOOPS = 5                 # Default loops
FIGHTS_PER_LOOP = 2       # Number of chicken fights per loop before cooking

# CLI argument overrides
CHARACTER_NAME = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("-") else DEFAULT_CHARACTER
CLI_LOOPS = int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2].isdigit() else LOOPS


def get_raw_chicken_count(char_info: dict) -> int:
    """Helper to count how many raw_chicken items are currently in inventory."""
    inventory = char_info.get("inventory", [])
    for slot in inventory:
        if slot.get("code") == "raw_chicken":
            return slot.get("quantity", 0)
    return 0


def chickens(name: Optional[str] = None, loops: Optional[int] = None, fights_per_loop: int = FIGHTS_PER_LOOP):
    """
    Fights chickens, cooks raw chicken drops, and deposits items into the bank.

    Args:
        name (str, optional): Character name (e.g. 'boya', 'baji'). Defaults to CLI arg or 'baji'.
        loops (int, optional): Number of automation loops to run. Defaults to CLI arg or 5.
        fights_per_loop (int, optional): Chicken fights per loop before cooking. Defaults to 2.
    """
    char_name = name or CHARACTER_NAME
    total_loops = loops if loops is not None else CLI_LOOPS

    print("=" * 60)
    print(f"Starting Chicken Automation for character '{char_name}' ({total_loops} Loops)")
    print("=" * 60)
    get_info(char_name)

    for loop in range(1, total_loops + 1):
        print(f"\n>>> [{char_name}] LOOP {loop}/{total_loops} <<<")

        # 1. Fight chickens
        print(f"\nStep 1: Fighting chickens ({fights_per_loop} rounds)...")
        fight_monster("chickens", count=fights_per_loop, auto_rest=True, prefer_food=True, name=char_name)

        # 2. Check inventory for raw chicken drops
        char_info = get_character(char_name)
        raw_qty = get_raw_chicken_count(char_info)
        print(f"\nStep 2: Inventory check -> Raw Chicken count: {raw_qty}")

        # 3. If raw chicken is in inventory, cook it
        if raw_qty > 0:
            print(f"Moving to Cooking Workshop & crafting {raw_qty}x Cooked Chicken...")
            craft_item("cooked chicken", quantity=raw_qty, auto_move=True, name=char_name)
        else:
            print("No raw chicken to cook in this iteration.")

        # 4. Heal up
        print("\nStep 3: Post-crafting health check & auto-heal...")
        heal_character(name=char_name, prefer_food=True)

    # 5. Bank Deposit Phase upon completion
    print("\n" + "=" * 60)
    print(f"Depositing remaining inventory items into Bank for '{char_name}'...")
    deposit_bank_items(name=char_name, auto_move=True)

    print("=" * 60)
    print(f"Completed Chicken Automation for '{char_name}'!")
    get_info(char_name)
    print("=" * 60)


run_chicken_farm_loop = chickens  # Alias for backwards compatibility


if __name__ == "__main__":
    chickens()
