#!/usr/bin/env python3
"""
Ash Wood Chopping & Plank Crafting Automation Script
-----------------------------------------------------
Usage from CLI:
    python3 ash.py [character_name] [planks_to_craft]
Example:
    python3 ash.py boya 5

Usage as Python module:
    from ash import ash
    ash("boya", planks=5)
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
DEFAULT_CHARACTER = "pants"  # Fallback character if not specified
PLANKS_TO_CRAFT = 5        # Default planks
WOOD_PER_PLANK = 10         # Ash Plank recipe requires 10 Ash Wood

# CLI argument overrides
CHARACTER_NAME = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("-") else DEFAULT_CHARACTER
CLI_PLANKS = int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2].isdigit() else PLANKS_TO_CRAFT


def get_item_quantity(char_info: dict, item_code: str) -> int:
    """Helper to count how many items of a given code are in inventory."""
    inventory = char_info.get("inventory", [])
    total = 0
    for slot in inventory:
        if slot.get("code") == item_code:
            total += slot.get("quantity", 0)
    return total


def ash(name: Optional[str] = None, planks: Optional[int] = None):
    """
    Chops Ash Wood in optimal batches upfront, crafts Ash Planks at the workshop,
    and deposits the planks into the bank when finished.

    Args:
        name (str, optional): Character name (e.g. 'boya', 'pants'). Defaults to CLI arg or 'pants'.
        planks (int, optional): Number of Ash Planks to craft. Defaults to CLI arg or 5.
    """
    char_name = name or CHARACTER_NAME
    target_planks = planks if planks is not None else CLI_PLANKS
    total_wood_needed = target_planks * WOOD_PER_PLANK

    print("=" * 60)
    print(f"Starting Ash Wood Chopping & Crafting for '{char_name}' ({target_planks} Planks = {total_wood_needed} Ash Wood)")
    print("=" * 60)
    get_info(char_name)

    # Step 1: Check current inventory for existing ash wood
    char_info = get_character(char_name)
    current_wood = get_item_quantity(char_info, "ash_wood")
    print(f"Current Ash Wood in inventory: {current_wood}/{total_wood_needed}")

    # Step 2: Optimal Pathing - Chop all needed ash wood UP FRONT on the ash tree tile
    if current_wood < total_wood_needed:
        wood_to_chop = total_wood_needed - current_wood
        print(f"\nPhase 1: Chopping {wood_to_chop} Ash Wood at the resource tile...")

        first_gather = True
        while current_wood < total_wood_needed:
            print(f"[{char_name}] Chopping... (Progress: {current_wood}/{total_wood_needed} wood)")
            
            # Gather resource (auto_move=True only needed for 1st action)
            gather_resource("ash tree", count=1, auto_move=first_gather, name=char_name)
            first_gather = False

            char_info = get_character(char_name)
            current_wood = get_item_quantity(char_info, "ash_wood")

    print(f"\nPhase 1 Complete! Total Ash Wood in inventory: {current_wood}")

    # Step 3: Optimal Pathing - Move to Woodcutting Workshop ONCE & craft all planks at once
    planks_possible = current_wood // WOOD_PER_PLANK
    if planks_possible > 0:
        print(f"\nPhase 2: Moving to Woodcutting Workshop & crafting {planks_possible}x Ash Plank(s)...")
        craft_item("ash plank", quantity=planks_possible, auto_move=True, name=char_name)
    else:
        print("Not enough Ash Wood to craft any planks.")

    # Step 4: Bank Deposit Phase upon completion
    print("\n" + "=" * 60)
    print(f"Depositing remaining inventory items into Bank for '{char_name}'...")
    deposit_bank_items(name=char_name, auto_move=True)

    print("=" * 60)
    print(f"Completed Ash Wood Automation for '{char_name}'!")
    get_info(char_name)
    print("=" * 60)


run_ash_automation = ash  # Alias for backwards compatibility


if __name__ == "__main__":
    ash()
