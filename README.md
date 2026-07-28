# Artifacts MMO Python Wrapper & Database Toolkit

A Python wrapper and SQLite data extraction toolkit for the [Artifacts MMO API](https://artifactsmmo.com/).

This project leverages a local SQLite database compiled from the OpenAPI specification to allow high-level, human-friendly function calls (e.g., `fight_monster("chickens")` or `craft_item("copper boots")`), automatically resolving entity names, locating the nearest map tile, executing movement, and managing action cooldowns.

---

## Table of Contents

- [Features](#features)
- [Setup & Prerequisites](#setup--prerequisites)
- [1. Building / Syncing the Local Database](#1-building--syncing-the-local-database)
- [2. Using the API Wrapper (`wrapper.py`)](#2-using-the-api-wrapper-wrapperpy)
  - [Character Status](#character-status)
  - [Movement](#movement)
  - [Automated Monster Combat (`fight_monster`)](#automated-monster-combat-fight_monster)
  - [Automated Crafting (`craft_item`)](#automated-crafting-craft_item)
  - [Resting](#resting)
- [3. Direct Database Queries (`GameDB`)](#3-direct-database-queries-gamedb)
- [Complete Quickstart Example](#complete-quickstart-example)

---

## Features

- **OpenAPI ETL Pipeline**: Extracts all `maps`, `items`, `monsters`, `npcs`, `resources`, and `tasks` into a structured SQLite database (`artifacts_game_data.db`).
- **Fuzzy & Friendly Name Resolution**: Pass human-readable entity names like `"chickens"`, `"flying snake"`, `"cooked chicken"`, or `"copper boots"`.
- **Intelligent Spatial Routing**: Finds the closest map tile (monsters, resources, workshops) using Manhattan distance relative to your character's current position.
- **Automatic Cooldown Management**: Reads server response cooldowns and pauses execution automatically.
- **Auto-Resting**: Restores HP post-combat.

---

## Setup & Prerequisites

1. Ensure Python 3.8+ is installed.
2. Create a `.env` file in the project root directory with your Artifacts credentials:

```env
API_TOKEN="your_artifacts_api_token_here"
CHARACTER_NAME="your_character_name"
```

---

## 1. Building / Syncing the Local Database

Before using the advanced wrapper features, populate your local SQLite database using the OpenAPI specification:

```bash
python3 fetch_artifacts_data.py --spec openapi-spec.json --db artifacts_game_data.db
```

### Script Arguments:
- `--spec`: Path to OpenAPI JSON spec file (default: `openapi-spec.json`).
- `--db`: Path to output SQLite database file (default: `artifacts_game_data.db`).
- `--page-size`: Pagination size for fetching (default: `100`).
- `--entities`: Specific entities to fetch or `all` (default: `all`).

---

## 2. Using the API Wrapper (`wrapper.py`)

Import the wrapper functions into your Python scripts:

```python
from wrapper import (
    get_info,
    get_character,
    move_character,
    fight_monster,
    craft_item,
    rest_character
)
```

---

### Character Status

#### `get_info(name=None)`
Prints a quick console summary of your character's HP and coordinates.

```python
get_info()
# Output:
# Character Name: baji
# HP: 120 / 120
# Location: 0, 1
```

#### `get_character(name=None)`
Returns the full dictionary of character details from the server.

```python
char_data = get_character()
print(char_data["x"], char_data["y"], char_data["level"])
```

---

### Movement

#### `move_character(x, y, name=None)`
Moves your character to specific `(x, y)` coordinates. Skips movement if you are already at the target location.

```python
move_character(x=0, y=1)
```

---

### Automated Monster Combat (`fight_monster`)

#### `fight_monster(monster=None, count=1, auto_move=True, auto_rest=True, prefer_food=True, name=None)`

Fights a monster by friendly name or code.

- **`monster`** *(str)*: Friendly monster name or code (e.g., `"chickens"`, `"Chicken"`, `"flying_snake"`, `"wolf"`).
- **`count`** *(int)*: Number of fight rounds to execute (default: `1`).
- **`auto_move`** *(bool)*: If `True`, looks up closest spawn tile in the database and moves there automatically (default: `True`).
- **`auto_rest`** *(bool)*: If `True`, heals character after combat (default: `True`).
- **`prefer_food`** *(bool)*: If `True`, checks inventory for edible foods (e.g., `Cooked Chicken`, `Apple`, `Cooked Gudgeon`) and eats food to restore HP before falling back to resting (default: `True`).

```python
# 1. Move to Chickens tile (0, 1), fight once, eat food if in inventory, else rest
fight_monster("chickens", prefer_food=True)

# 2. Move to Flying Snake tile, fight 3 rounds, and heal
fight_monster(monster="flying snake", count=3, auto_rest=True, prefer_food=True)
```

---

### Healing & Consumables (`heal_character`, `use_item`)

#### `heal_character(prefer_food=True, name=None)`
Checks missing HP and heals the character. If `prefer_food=True` and consumable food exists in inventory, automatically eats food to recover HP; otherwise falls back to resting.

```python
from wrapper import heal_character, use_item

# Heals using inventory food first, falling back to rest if needed
heal_character(prefer_food=True)

# Manually use a consumable item (e.g. food, potion, gem bag)
use_item("cooked chicken", quantity=1)
```

---

### Automated Crafting (`craft_item`)

#### `craft_item(item, quantity=1, auto_move=True, name=None)`

Crafts an item by friendly name or code.

- **`item`** *(str)*: Friendly item name or code (e.g., `"cooked chicken"`, `"copper boots"`, `"copper bar"`, `"ash plank"`).
- **`quantity`** *(int)*: Quantity of items to craft (default: `1`).
- **`auto_move`** *(bool)*: If `True`, resolves the crafting skill, finds the closest workshop tile on the map, and moves there automatically (default: `True`).

```python
# 1. Craft 1 Cooked Chicken (moves to cooking workshop at 1, 1 automatically)
craft_item("cooked chicken", quantity=1)

# 2. Craft 5 Copper Bars (moves to mining/forge workshop at 1, 5 automatically)
craft_item("copper bar", quantity=5)

# 3. Craft Copper Boots (moves to gearcrafting workshop at 3, 1 automatically)
craft_item("copper boots", quantity=1)
```

---

### Gathering Resources (`gather_resource`)

#### `gather_resource(resource, count=1, auto_move=True, name=None)`

Gathers a resource by friendly name or code.

- **`resource`** *(str)*: Friendly resource name or code (e.g., `"copper"`, `"ash tree"`, `"copper rocks"`).
- **`count`** *(int)*: Number of gathering actions to execute (default: `1`).
- **`auto_move`** *(bool)*: If `True`, resolves the closest resource map tile from the database and moves there automatically (default: `True`).

```python
from wrapper import gather_resource

# Move to copper rocks (2, 0) and gather once
gather_resource("copper")

# Move to ash tree (-1, 0) and gather 5 times
gather_resource("ash tree", count=5)
```

---

### Bank Deposits (`deposit_bank_items`)

#### `deposit_bank_items(items=None, exclude_items=None, auto_move=True, name=None)`
Deposits items from a character's inventory into the bank.

- **`items`**: Specific list of item objects or names to deposit. If `None`, deposits all non-empty inventory slots.
- **`exclude_items`**: Optional list of item codes to keep in inventory (e.g. `["cooked_chicken"]`).
- **`auto_move`**: If `True`, moves character to the nearest bank tile before depositing.

```python
from wrapper import deposit_bank_items

# Move to nearest bank tile and deposit all inventory items for character 'baji'
deposit_bank_items(name="baji")

# Deposit all items except cooked chicken for character 'chogi'
deposit_bank_items(exclude_items=["cooked_chicken"], name="chogi")
```

---

### Multi-Character Support & Automated Scripts

### Parallel Execution & TUI Dashboard (`main.py` & `tui_dashboard.py`)

Run multiple character tasks concurrently in parallel threads while rendering a live tiled terminal UI (TUI) dashboard using [Rich](https://github.com/Textualize/rich):

```bash
python3 main.py
```

#### Configuring Parallel Tasks in `main.py`:

```python
from chickens import chickens
from copper import copper
from ash import ash
from tui_dashboard import run_parallel_dashboard

# Define character tasks to run concurrently:
# Format: (character_name, task_title, function, kwargs_dict)
character_tasks = [
    ("baji", "Chicken Farming", chickens, {"loops": 5}),
    ("chogi", "Copper Smelting", copper, {"bars": 10}),
    ("pants", "Ash Woodworking", ash, {"planks": 10}),
]

# Launches all workers in parallel threads with a tiled live TUI dashboard
run_parallel_dashboard(character_tasks)
```

#### TUI Dashboard Features:
- **Tiled Columns**: Real-time side-by-side status panels for every active character.
- **Live Action Status**: Color-coded indicators for combat, gathering, crafting, moving, resting, and bank deposits.
- **HP Gauges & Location**: Displays current HP and map coordinates in real time.
- **Cooldown Progress Bars**: Visual progress bar countdowns during action cooldowns (`[██████░░░░] 12.3s`).
- **Action Log Snippets**: Displays the last 5 log events for each character.

---

### Standalone CLI Script Executions

Individual scripts can also be run independently for single-character automation:

```bash
# Chickens: python3 chickens.py [character_name] [loops]
python3 chickens.py boya 5

# Copper: python3 copper.py [character_name] [bars_to_smelt]
python3 copper.py chogi 10

# Ash: python3 ash.py [character_name] [planks_to_craft]
python3 ash.py pants 10
```

---

### Resting

#### `rest_character(name=None)`
Restores missing HP to maximum and waits out the resting cooldown.

```python
rest_character()
```

---

## 3. Direct Database Queries (`GameDB`)

You can also use the `GameDB` helper class to inspect game data locally without calling the API:

```python
from wrapper import get_db

db = get_db()

# Resolve monster info
monster = db.resolve_monster("flying snake")
print(monster["code"], monster["level"], monster["hp"])

# Find closest spawn tile for a monster
tile = db.find_closest_tile_for_entity("monster", monster["code"], char_x=0, char_y=0)
print(f"Spawn tile: x={tile[0]}, y={tile[1]}, layer={tile[2]}")

# Resolve craftable item info
item = db.resolve_item("copper boots")
print(item["craft"]) # {'skill': 'gearcrafting', 'level': 1, 'items': [{'code': 'copper_bar', 'quantity': 8}]}

# Find closest workshop for a skill
ws_tile = db.find_closest_workshop("gearcrafting", char_x=0, char_y=0)
print(f"Workshop location: {ws_tile}")
```

---

## Complete Quickstart Example

Create a file named `main.py` in the repository root:

```python
from wrapper import get_info, fight_monster, craft_item, rest_character

def main():
    print("=== Character Status ===")
    get_info()

    print("\n=== Farming Chickens ===")
    # Move to chickens, fight 2 rounds, and heal up
    fight_monster("chickens", count=2, auto_rest=True)

    print("\n=== Cooking ===")
    # Move to cooking workshop and craft 1 Cooked Chicken
    craft_item("cooked chicken", quantity=1)

if __name__ == "__main__":
    main()
```

Run it with:
```bash
python3 main.py
```
