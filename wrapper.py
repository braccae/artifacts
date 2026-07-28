"""
Artifacts API Wrapper with Local Database Integration
---------------------------------------------------
Leverages local SQLite database (artifacts_game_data.db) to map friendly entity names
(e.g., 'chickens', 'Ash Tree', 'copper') to exact API codes and map coordinates.
"""

import os
import re
import sqlite3
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple, Union

import requests

def load_env(env_path: Union[str, Path] = ".env") -> None:
    """Fallback .env file loader using standard library."""
    path = Path(env_path)
    if path.is_file():
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, val = line.split("=", 1)
                    os.environ.setdefault(key.strip(), val.strip().strip("'\""))

try:
    import dotenv
    dotenv.load_dotenv()
except ImportError:
    load_env()

API_BASE = "https://api.artifactsmmo.com"
TOKEN = os.getenv("API_TOKEN")
DEFAULT_CHARACTER = os.getenv("CHARACTER_NAME")
DEFAULT_DB_PATH = Path(__file__).parent / "artifacts_game_data.db"

headers = {
    "Authorization": f"Bearer {TOKEN}",
    "Content-Type": "application/json",
    "Accept": "application/json"
}


class GameDB:
    """Helper for querying local SQLite database generated from OpenAPI spec."""

    def __init__(self, db_path: Union[str, Path] = DEFAULT_DB_PATH):
        self.db_path = Path(db_path)
        if not self.db_path.exists():
            raise FileNotFoundError(
                f"Local database not found at {self.db_path.absolute()}. "
                f"Please run fetch_artifacts_data.py first to build the database."
            )

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    @staticmethod
    def _manhattan_distance(x1: int, y1: int, x2: int, y2: int) -> int:
        return abs(x1 - x2) + abs(y1 - y2)

    def resolve_monster(self, search_term: str) -> Optional[Dict[str, Any]]:
        """Resolves friendly monster names/codes (e.g. 'chickens', 'Chicken', 'flying_snake') to monster data."""
        term = search_term.strip().lower()
        singular_term = term.rstrip('s') if term.endswith('s') and len(term) > 3 else term

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT code, name, level, hp, type FROM monsters
                WHERE LOWER(code) = ? OR LOWER(name) = ?
                   OR LOWER(code) = ? OR LOWER(name) = ?
                   OR LOWER(code) LIKE ? OR LOWER(name) LIKE ?
                ORDER BY level ASC LIMIT 1
            """, (term, term, singular_term, singular_term, f"%{singular_term}%", f"%{singular_term}%"))
            row = cursor.fetchone()
            return dict(row) if row else None

    def find_closest_tile_for_entity(
        self,
        entity_type: str,
        entity_code: str,
        char_x: Optional[int] = None,
        char_y: Optional[int] = None
    ) -> Optional[Tuple[int, int, str]]:
        """Finds closest (x, y, layer) map tile for a given interaction entity (monster, resource, etc.)."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT x, y, layer FROM maps
                WHERE json_extract(interactions, '$.content.type') = ?
                  AND json_extract(interactions, '$.content.code') = ?
            """, (entity_type, entity_code))
            tiles = cursor.fetchall()

        if not tiles:
            return None

        if char_x is None or char_y is None:
            tile = tiles[0]
            return (tile["x"], tile["y"], tile["layer"])

        # Find closest tile by Manhattan distance
        closest = min(
            tiles,
            key=lambda t: self._manhattan_distance(char_x, char_y, t["x"], t["y"])
        )
        return (closest["x"], closest["y"], closest["layer"])

    def resolve_item(self, search_term: str) -> Optional[Dict[str, Any]]:
        """Resolves friendly item names/codes (e.g. 'copper boots', 'cooked chicken') to item data."""
        term = search_term.strip().lower()
        singular_term = term.rstrip('s') if term.endswith('s') and len(term) > 3 else term

        import json
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT code, name, level, type, subtype, description, craft, raw_json FROM items
                WHERE LOWER(code) = ? OR LOWER(name) = ?
                   OR LOWER(code) = ? OR LOWER(name) = ?
                   OR LOWER(code) LIKE ? OR LOWER(name) LIKE ?
                ORDER BY level ASC LIMIT 1
            """, (term, term, singular_term, singular_term, f"%{singular_term}%", f"%{singular_term}%"))
            row = cursor.fetchone()
            if not row:
                return None
            data = dict(row)
            if data.get("craft"):
                data["craft"] = json.loads(data["craft"])
            return data

    def find_closest_workshop(
        self,
        skill: str,
        char_x: Optional[int] = None,
        char_y: Optional[int] = None
    ) -> Optional[Tuple[int, int, str]]:
        """Finds closest (x, y, layer) map tile for a specific workshop skill (e.g. 'cooking', 'gearcrafting')."""
        return self.find_closest_tile_for_entity("workshop", skill, char_x, char_y)

    def get_edible_foods(self) -> Dict[str, Dict[str, Any]]:
        """Returns a mapping of food item_code -> {'name': name, 'heal': heal_amount} for consumable healing items."""
        import json
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT code, name, effects FROM items
                WHERE type = 'consumable' AND effects LIKE '%heal%'
            """)
            foods = {}
            for code, name, effects_json in cursor.fetchall():
                if effects_json:
                    effects = json.loads(effects_json)
                    for eff in effects:
                        if eff.get("code") == "heal":
                            foods[code] = {"name": name, "heal": eff.get("value", 0)}
            return foods

    def resolve_resource(self, search_term: str) -> Optional[Dict[str, Any]]:
        """Resolves friendly resource names/codes (e.g. 'copper', 'ash tree', 'copper rocks') to resource data."""
        term = search_term.strip().lower()
        singular_term = term.rstrip('s') if term.endswith('s') and len(term) > 3 else term

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT code, name, skill, level FROM resources
                WHERE LOWER(code) = ? OR LOWER(name) = ?
                   OR LOWER(code) = ? OR LOWER(name) = ?
                   OR LOWER(code) LIKE ? OR LOWER(name) LIKE ?
                ORDER BY level ASC LIMIT 1
            """, (term, term, singular_term, singular_term, f"%{singular_term}%", f"%{singular_term}%"))
            row = cursor.fetchone()
            return dict(row) if row else None


# Global DB instance
_db_instance = None

def get_db() -> GameDB:
    global _db_instance
    if _db_instance is None:
        _db_instance = GameDB()
    return _db_instance


def extract_cooldown_seconds(response_json: Optional[Dict[str, Any]]) -> float:
    """Extracts remaining cooldown seconds from success responses, nested data dicts, or error payloads."""
    if not response_json or not isinstance(response_json, dict):
        return 0.0

    # 1. Check nested 'data' -> 'cooldown'
    data = response_json.get("data")
    if isinstance(data, dict) and "cooldown" in data:
        cd = data["cooldown"]
        if isinstance(cd, dict):
            return float(cd.get("remaining_seconds", 0.0))
        elif isinstance(cd, (int, float)):
            return float(cd)

    # 2. Check top-level 'cooldown'
    if "cooldown" in response_json:
        cd = response_json["cooldown"]
        if isinstance(cd, dict):
            return float(cd.get("remaining_seconds", 0.0))
        elif isinstance(cd, (int, float)):
            return float(cd)

    # 3. Check 'error' -> 'message' (e.g. "The character is in cooldown: 57.49 seconds remaining.")
    error = response_json.get("error")
    if isinstance(error, dict):
        msg = error.get("message", "")
        match = re.search(r"cooldown:\s*([\d.]+)", msg, re.IGNORECASE)
        if match:
            return float(match.group(1))

    return 0.0


_TRACKER_CALLBACK: Optional[Callable] = None


def register_tracker_callback(cb: Callable) -> None:
    """Registers a callback function for TUI status updates."""
    global _TRACKER_CALLBACK
    _TRACKER_CALLBACK = cb


def update_character_status(char_name: Optional[str], **kwargs) -> None:
    """Sends status updates to registered TUI dashboard tracker if available."""
    if _TRACKER_CALLBACK and char_name:
        _TRACKER_CALLBACK(char_name, **kwargs)


def handle_cooldown(response_json: Optional[Dict[str, Any]], char_name: Optional[str] = None) -> float:
    """Reads cooldown from server response (success or error) and sleeps for that duration."""
    if not response_json:
        return 0.0

    cd_seconds = extract_cooldown_seconds(response_json)
    if cd_seconds > 0:
        sleep_time = cd_seconds + 0.35  # Buffer to guarantee cooldown expiration on server
        if char_name:
            update_character_status(
                char_name,
                cooldown_remaining=cd_seconds,
                cooldown_total=cd_seconds,
                log_msg=f"Cooldown {cd_seconds:.1f}s"
            )
        else:
            print(f"Cooldown active: {cd_seconds:.2f}s remaining. Sleeping for {sleep_time:.2f}s...")
        time.sleep(sleep_time)
        return cd_seconds
    return 0.0


def get_all_characters() -> List[Dict[str, Any]]:
    """Lists all characters on the account from the API."""
    url = f"{API_BASE}/my/characters"
    res = requests.get(url, headers=headers, timeout=10)
    if res.status_code == 200:
        return res.json().get("data", [])
    print(f"Error listing account characters: {res.status_code} - {res.text}")
    return []


def get_character_name(name: Optional[str] = None) -> str:
    """Helper to resolve target character name, defaulting to env or first available account character."""
    if name:
        return name
    if DEFAULT_CHARACTER:
        return DEFAULT_CHARACTER
    chars = get_all_characters()
    if chars:
        return chars[0]["name"]
    raise ValueError("No character specified and no characters found on account.")


def get_character(name: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Gets detailed character info from API."""
    char_name = get_character_name(name)

    url = f"{API_BASE}/characters/{char_name}"
    res = requests.get(url, headers=headers, timeout=10)
    if res.status_code == 200:
        data = res.json()["data"]
        hp_str = f"{data.get('hp', 0)}/{data.get('max_hp', 0)}"
        loc_str = f"({data.get('x', 0)}, {data.get('y', 0)})"
        inv = data.get("inventory", [])
        inv_items = [f"{i['quantity']}x {i['code']}" for i in inv if i.get("code") and i.get("quantity", 0) > 0]
        inv_summary = ", ".join(inv_items) if inv_items else "Empty"

        update_character_status(
            char_name,
            hp_str=hp_str,
            location=loc_str,
            inventory_summary=inv_summary
        )
        return data
    print(f"Error fetching character info: {res.status_code} - {res.text}")
    return None


def get_info(name: Optional[str] = None) -> None:
    """Prints basic summary of character status."""
    char_data = get_character(name)
    if char_data:
        print(f"Character Name: {char_data['name']}")
        print(f"HP: {char_data['hp']} / {char_data['max_hp']}")
        print(f"Location: {char_data['x']}, {char_data['y']}")


def move_character(name: Optional[str] = None, x: Optional[int] = None, y: Optional[int] = None) -> Optional[Dict[str, Any]]:
    """Moves character to target (x, y) coordinates."""
    char_name = get_character_name(name)
    update_character_status(char_name, status=f"Moving to ({x}, {y})", location=f"({x}, {y})")

    # Check current position first to avoid 490 (Already at destination) error
    char_info = get_character(char_name)
    if char_info:
        update_character_status(char_name, hp_str=f"{char_info['hp']}/{char_info['max_hp']}")
        if char_info["x"] == x and char_info["y"] == y:
            update_character_status(char_name, status=f"At ({x}, {y})", location=f"({x}, {y})", log_msg=f"Already at ({x}, {y})")
            return char_info

    url = f"{API_BASE}/my/{char_name}/action/move"
    payload = {"x": x, "y": y}
    res = requests.post(url, headers=headers, json=payload, timeout=10)
    res_data = res.json() if res.content else {}

    if res.status_code == 200:
        update_character_status(char_name, status=f"Moved to ({x}, {y})", location=f"({x}, {y})", log_msg=f"Moved to ({x}, {y})")
        handle_cooldown(res_data, char_name)
        return res_data.get("data")
    elif res.status_code == 490:
        update_character_status(char_name, status=f"At ({x}, {y})", location=f"({x}, {y})")
        return None
    else:
        err_msg = res_data.get("error", {}).get("message", f"HTTP {res.status_code}")
        update_character_status(char_name, status=f"Move Error: {err_msg}", log_msg=f"Move error: {err_msg}")
        handle_cooldown(res_data, char_name)
        return None


def rest_character(name: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Restores missing HP for character."""
    char_name = get_character_name(name)
    update_character_status(char_name, status="Resting...")
    url = f"{API_BASE}/my/{char_name}/action/rest"
    res = requests.post(url, headers=headers, timeout=10)
    res_data = res.json() if res.content else {}

    if res.status_code == 200:
        data = res_data.get("data", {})
        hp_restored = data.get("hp_restored", 0)
        char = data.get("character", {})
        curr_hp = char.get("hp", "N/A")
        max_hp = char.get("max_hp", "N/A")
        update_character_status(
            char_name,
            status=f"Rested (+{hp_restored} HP)",
            hp_str=f"{curr_hp}/{max_hp}",
            log_msg=f"Rested (+{hp_restored} HP)"
        )
        handle_cooldown(res_data, char_name)
        return data
    else:
        err_msg = res_data.get("error", {}).get("message", f"HTTP {res.status_code}")
        update_character_status(char_name, status=f"Rest Error: {err_msg}", log_msg=f"Rest Error: {err_msg}")
        handle_cooldown(res_data, char_name)
        return None


def use_item(item: str, quantity: int = 1, name: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Uses a consumable item (e.g. food, potions, bags)."""
    char_name = get_character_name(name)
    db = get_db()

    item_info = db.resolve_item(item)
    item_code = item_info["code"] if item_info else item.lower()
    item_name = item_info["name"] if item_info else item

    update_character_status(char_name, status=f"Using {item_name}")

    url = f"{API_BASE}/my/{char_name}/action/use"
    payload = {"code": item_code, "quantity": quantity}
    res = requests.post(url, headers=headers, json=payload, timeout=10)
    res_data = res.json() if res.content else {}

    if res.status_code == 200:
        update_character_status(char_name, status=f"Used {quantity}x {item_name}", log_msg=f"Used {quantity}x {item_name}")
        handle_cooldown(res_data, char_name)
        return res_data.get("data")
    else:
        err_msg = res_data.get("error", {}).get("message", f"HTTP {res.status_code}")
        update_character_status(char_name, status=f"Use Error: {err_msg}", log_msg=f"Use Item Error ({item_name}): {err_msg}")
        handle_cooldown(res_data, char_name)
        return None


def heal_character(name: Optional[str] = None, prefer_food: bool = True) -> Optional[Dict[str, Any]]:
    """
    Heals character. If prefer_food is True and edible food exists in inventory,
    eats food to restore HP. Otherwise falls back to rest_character().
    """
    import math
    char_name = get_character_name(name)
    char_info = get_character(char_name)
    if not char_info:
        return None

    missing_hp = char_info["max_hp"] - char_info["hp"]
    if missing_hp <= 0:
        return char_info

    if prefer_food:
        db = get_db()
        edible_foods = db.get_edible_foods()
        inventory = char_info.get("inventory", [])

        # Find food items present in character inventory
        available_food = []
        for slot in inventory:
            code = slot.get("code")
            qty = slot.get("quantity", 0)
            if code in edible_foods and qty > 0:
                available_food.append({
                    "code": code,
                    "name": edible_foods[code]["name"],
                    "heal": edible_foods[code]["heal"],
                    "quantity": qty
                })

        if available_food:
            # Sort food by heal amount (descending)
            available_food.sort(key=lambda f: f["heal"], reverse=True)

            print(f"HP: {char_info['hp']}/{char_info['max_hp']} (Missing {missing_hp} HP). Found food in inventory: {[f['name'] for f in available_food]}")

            for food in available_food:
                heal_per_item = food["heal"]
                needed_qty = min(food["quantity"], math.ceil(missing_hp / heal_per_item))

                if needed_qty > 0:
                    print(f"Eating {needed_qty}x {food['name']} (+{heal_per_item * needed_qty} HP)...")
                    result = use_item(food["code"], quantity=needed_qty, name=char_name)
                    if result:
                        char_info = get_character(char_name)
                        if char_info:
                            missing_hp = char_info["max_hp"] - char_info["hp"]
                            if missing_hp <= 0:
                                return char_info

    # Fallback to resting if still damaged or no food available
    if char_info and char_info["hp"] < char_info["max_hp"]:
        print("No food available or still injured. Resting to recover HP...")
        return rest_character(char_name)
    return char_info


def fight_monster(
    monster: Optional[str] = None,
    name: Optional[str] = None,
    auto_move: bool = True,
    auto_rest: bool = True,
    prefer_food: bool = True,
    count: int = 1
) -> Optional[Dict[str, Any]]:
    """
    Fights a monster by friendly name or code (e.g., 'chickens', 'Chicken', 'flying_snake').
    If auto_move is True, automatically uses local DB to find closest monster tile and moves there.
    If auto_rest is True, heals character after fight (eats food if present in inventory, otherwise rests).
    """
    char_name = get_character_name(name)
    
    if monster and auto_move:
        db = get_db()
        monster_info = db.resolve_monster(monster)
        if not monster_info:
            print(f"Error: Monster '{monster}' could not be resolved from local DB.")
            return None
        
        m_code = monster_info["code"]
        m_name = monster_info["name"]
        
        char_info = get_character(char_name)
        if not char_info:
            print(f"Error: Could not retrieve info for character '{char_name}'.")
            return None

        curr_x, curr_y = char_info["x"], char_info["y"]
        target_tile = db.find_closest_tile_for_entity("monster", m_code, curr_x, curr_y)
        
        if not target_tile:
            print(f"Error: No map tile found for monster '{m_name}' ({m_code}).")
            return None
        
        target_x, target_y, layer = target_tile
        print(f"Target Monster: {m_name} | Target Tile: ({target_x}, {target_y}) [{layer}]")
        
        if curr_x != target_x or curr_y != target_y:
            print(f"Moving character '{char_name}' from ({curr_x}, {curr_y}) -> ({target_x}, {target_y})...")
            move_result = move_character(char_name, target_x, target_y)

    last_result = None
    url = f"{API_BASE}/my/{char_name}/action/fight"

    for i in range(count):
        if count > 1:
            print(f"--- Fight Round {i + 1}/{count} ---")
        update_character_status(char_name, status=f"Fighting {monster or 'monster'}")
        res = requests.post(url, headers=headers, timeout=10)
        res_data = res.json() if res.content else {}

        if res.status_code == 200:
            fight_info = res_data["data"]["fight"]
            res_type = fight_info['result']
            xp = fight_info['characters'][0]['xp']
            char_res = fight_info['characters'][0]
            hp_str = f"{char_res.get('hp', 120)}/{char_res.get('max_hp', 120)}"
            print(f"The fight ended in {res_type}! XP Gained: {xp}")
            update_character_status(
                char_name,
                status=f"Fight {res_type.capitalize()}",
                hp_str=hp_str,
                log_msg=f"Fight {res_type} vs {monster} (+{xp}XP)"
            )
            handle_cooldown(res_data, char_name)
            last_result = res_data["data"]
        else:
            err_msg = res_data.get("error", {}).get("message", f"HTTP {res.status_code}")
            print(f"Fight Error: {err_msg}")
            update_character_status(char_name, status=f"Fight Error: {err_msg}", log_msg=f"Fight Error: {err_msg}")
            handle_cooldown(res_data, char_name)
            break

    if auto_rest:
        heal_character(char_name, prefer_food=prefer_food)

    return last_result


def craft_item(
    item: str,
    quantity: int = 1,
    name: Optional[str] = None,
    auto_move: bool = True
) -> Optional[Dict[str, Any]]:
    """
    Crafts an item by friendly name or code (e.g., 'copper boots', 'cooked chicken', 'copper bar').
    If auto_move is True, automatically uses local DB to find the workshop for the item's skill and moves there.
    """
    char_name = get_character_name(name)
    db = get_db()

    item_info = db.resolve_item(item)
    if not item_info:
        print(f"Error: Item '{item}' could not be resolved from local DB.")
        return None

    craft_data = item_info.get("craft")
    if not craft_data:
        print(f"Error: Item '{item_info['name']}' ({item_info['code']}) is not craftable.")
        return None

    skill = craft_data.get("skill")
    item_code = item_info["code"]
    item_name = item_info["name"]

    print(f"Crafting Target: {item_name} x{quantity} | Skill Required: {skill} (Level {craft_data.get('level', 1)})")
    update_character_status(char_name, status=f"Crafting {item_name} x{quantity}")

    if auto_move:
        char_info = get_character(char_name)
        if not char_info:
            print(f"Error: Could not retrieve info for character '{char_name}'.")
            return None

        curr_x, curr_y = char_info["x"], char_info["y"]
        target_tile = db.find_closest_workshop(skill, curr_x, curr_y)

        if not target_tile:
            print(f"Error: No workshop map tile found for skill '{skill}'.")
            return None

        target_x, target_y, layer = target_tile
        print(f"Workshop Location: ({target_x}, {target_y}) [{layer}]")

        if curr_x != target_x or curr_y != target_y:
            print(f"Moving character '{char_name}' from ({curr_x}, {curr_y}) -> ({target_x}, {target_y})...")
            move_result = move_character(char_name, target_x, target_y)

    url = f"{API_BASE}/my/{char_name}/action/crafting"
    payload = {"code": item_code, "quantity": quantity}
    res = requests.post(url, headers=headers, json=payload, timeout=10)
    res_data = res.json() if res.content else {}

    if res.status_code == 200:
        crafted_details = res_data["data"]["details"]
        crafted_qty = crafted_details['items'][0]['quantity']
        print(f"Successfully crafted {crafted_qty}x {item_name}! XP Gained: {crafted_details['xp']}")
        update_character_status(
            char_name,
            status=f"Crafted {crafted_qty}x {item_name}",
            log_msg=f"Crafted {crafted_qty}x {item_name} (+{crafted_details['xp']}XP)"
        )
        handle_cooldown(res_data, char_name)
        return res_data.get("data")
    else:
        err_msg = res_data.get("error", {}).get("message", f"HTTP {res.status_code}")
        print(f"Crafting Error: {err_msg}")
        update_character_status(char_name, status=f"Craft Error: {err_msg}", log_msg=f"Craft Error: {err_msg}")
        handle_cooldown(res_data, char_name)
        return None


def gather_resource(
    resource: Optional[str] = None,
    name: Optional[str] = None,
    auto_move: bool = True,
    count: int = 1
) -> Optional[Dict[str, Any]]:
    """
    Gathers a resource by friendly name or code (e.g., 'copper', 'ash tree', 'copper rocks').
    If auto_move is True, automatically uses local DB to find closest resource tile and moves there.
    Executes gathering `count` times, handling cooldowns automatically.
    """
    char_name = get_character_name(name)

    if resource and auto_move:
        db = get_db()
        resource_info = db.resolve_resource(resource)
        if not resource_info:
            print(f"Error: Resource '{resource}' could not be resolved from local DB.")
            return None

        r_code = resource_info["code"]
        r_name = resource_info["name"]

        char_info = get_character(char_name)
        if not char_info:
            print(f"Error: Could not retrieve info for character '{char_name}'.")
            return None

        curr_x, curr_y = char_info["x"], char_info["y"]
        target_tile = db.find_closest_tile_for_entity("resource", r_code, curr_x, curr_y)

        if not target_tile:
            print(f"Error: No map tile found for resource '{r_name}' ({r_code}).")
            return None

        target_x, target_y, layer = target_tile
        print(f"Target Resource: {r_name} | Location: ({target_x}, {target_y}) [{layer}]")

        if curr_x != target_x or curr_y != target_y:
            print(f"Moving character '{char_name}' from ({curr_x}, {curr_y}) -> ({target_x}, {target_y})...")
            move_result = move_character(char_name, target_x, target_y)

    last_result = None
    url = f"{API_BASE}/my/{char_name}/action/gathering"

    for i in range(count):
        if count > 1:
            print(f"--- Gathering Round {i + 1}/{count} ---")
        update_character_status(char_name, status=f"Gathering {resource or 'resource'}")
        res = requests.post(url, headers=headers, timeout=10)
        res_data = res.json() if res.content else {}

        if res.status_code == 200:
            details = res_data["data"]["details"]
            items_gathered = details.get("items", [])
            items_str = ", ".join([f"{it['quantity']}x {it['code']}" for it in items_gathered])
            print(f"Gathered: {items_str} | XP Gained: {details.get('xp', 0)}")
            update_character_status(
                char_name,
                status=f"Gathered {items_str}",
                log_msg=f"Gathered {items_str} (+{details.get('xp', 0)}XP)"
            )
            handle_cooldown(res_data, char_name)
            last_result = res_data["data"]
        else:
            err_msg = res_data.get("error", {}).get("message", f"HTTP {res.status_code}")
            print(f"Gathering Error: {err_msg}")
            update_character_status(char_name, status=f"Gather Error: {err_msg}", log_msg=f"Gather Error: {err_msg}")
            handle_cooldown(res_data, char_name)
            break

    return last_result


def deposit_bank_items(
    items: Optional[List[Dict[str, Any]]] = None,
    exclude_items: Optional[List[str]] = None,
    name: Optional[str] = None,
    auto_move: bool = True
) -> Optional[Dict[str, Any]]:
    """
    Deposits items from character inventory into the bank.
    If items is None, deposits all inventory items except those in exclude_items.
    If auto_move is True, moves character to nearest bank tile before depositing.
    """
    char_name = get_character_name(name)
    char_info = get_character(char_name)
    if not char_info:
        print(f"Error: Could not retrieve info for character '{char_name}'.")
        return None

    db = get_db()
    exclude_set = set([i.lower() for i in (exclude_items or [])])

    items_to_deposit = []

    if items is None:
        inventory = char_info.get("inventory", [])
        for slot in inventory:
            code = slot.get("code")
            qty = slot.get("quantity", 0)
            if code and qty > 0 and code.lower() not in exclude_set:
                items_to_deposit.append({"code": code, "quantity": qty})
    else:
        for item in items:
            if isinstance(item, dict):
                code = item.get("code")
                qty = item.get("quantity", 1)
            else:
                item_info = db.resolve_item(str(item))
                code = item_info["code"] if item_info else str(item).lower()
                qty = 1
            if code and code.lower() not in exclude_set:
                items_to_deposit.append({"code": code, "quantity": qty})

    if not items_to_deposit:
        print(f"No items to deposit for character '{char_name}'.")
        update_character_status(char_name, status="No Items to Deposit", log_msg="No items to deposit in bank")
        return char_info

    print(f"Preparing to deposit {len(items_to_deposit)} item type(s) into bank for '{char_name}'...")
    update_character_status(char_name, status="Depositing into Bank")

    if auto_move:
        curr_x, curr_y = char_info["x"], char_info["y"]
        target_tile = db.find_closest_tile_for_entity("bank", "bank", curr_x, curr_y)
        if not target_tile:
            print("Error: No bank map tile found.")
            return None

        target_x, target_y, layer = target_tile
        print(f"Bank Location: ({target_x}, {target_y}) [{layer}]")

        if curr_x != target_x or curr_y != target_y:
            print(f"Moving character '{char_name}' from ({curr_x}, {curr_y}) -> ({target_x}, {target_y})...")
            move_character(char_name, target_x, target_y)

    last_result = None
    url = f"{API_BASE}/my/{char_name}/action/bank/deposit/item"

    batch_size = 20
    for i in range(0, len(items_to_deposit), batch_size):
        batch = items_to_deposit[i:i + batch_size]
        res = requests.post(url, headers=headers, json=batch, timeout=10)
        res_data = res.json() if res.content else {}

        if res.status_code == 200:
            dep_items = res_data["data"].get("items", [])
            dep_str = ", ".join([f"{it['quantity']}x {it['code']}" for it in dep_items])
            print(f"Successfully deposited into bank: {dep_str}")
            update_character_status(char_name, status=f"Deposited {dep_str}", log_msg=f"Bank deposited {dep_str}")
            handle_cooldown(res_data, char_name)
            last_result = res_data.get("data")
        else:
            err_msg = res_data.get("error", {}).get("message", f"HTTP {res.status_code}")
            print(f"Bank Deposit Error: {err_msg}")
            update_character_status(char_name, status=f"Bank Error: {err_msg}", log_msg=f"Bank Deposit Error: {err_msg}")
            handle_cooldown(res_data, char_name)
            break

    return last_result


if __name__ == "__main__":
    # Quick demonstration if run directly
    print("Testing GameDB Monster Resolution...")
    db = get_db()
    for sample in ["chickens", "flying snake", "wolf"]:
        m = db.resolve_monster(sample)
        if m:
            tile = db.find_closest_tile_for_entity("monster", m["code"], 0, 0)
            print(f"  Query: '{sample:14s}' -> Monster: {m['name']:15s} | Location: {tile}")

    print("\nTesting GameDB Crafting Item & Workshop Resolution...")
    for item_sample in ["copper boots", "cooked chicken", "copper bar", "ash plank"]:
        it = db.resolve_item(item_sample)
        if it and it.get("craft"):
            skill = it["craft"]["skill"]
            ws_tile = db.find_closest_workshop(skill, 0, 0)
            print(f"  Craftable Item: '{it['name']:18s}' | Skill: {skill:15s} | Workshop Location: {ws_tile}")

