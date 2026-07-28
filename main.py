#!/usr/bin/env python3
"""
Main Multi-Character Parallel Automation Script & TUI Dashboard
--------------------------------------------------------------
Launches parallel threads for your account characters and renders a real-time
tiled TUI dashboard showing live action status, location, HP, and cooldowns.

Usage:
    python3 main.py
"""

from chickens import chickens
from copper import copper
from ash import ash
from tui_dashboard import run_parallel_dashboard
from wrapper import get_all_characters


def main():
    # Define parallel tasks for account characters
    # Format: (character_name, task_title, function, kwargs_dict)
    character_tasks = [
        ("baji", "Chicken Farming", chickens, {"loops": 50}),
        ("chogi", "Copper Smelting", copper, {"bars": 50}),
        ("pants", "Ash Woodworking", ash, {"planks": 50}),
        ("boya", "Copper Smelting", copper, {"bars": 50}),
    ]

    print("Launching Multi-Character Parallel TUI Dashboard...")
    run_parallel_dashboard(character_tasks)


if __name__ == "__main__":
    main()
