#!/usr/bin/env python3
"""
Artifacts MMO Data Extractor & SQLite Exporter
----------------------------------------------
Generates and populates a SQLite database containing all maps, items, monsters, npcs,
resources, and tasks using the Artifacts MMO OpenAPI spec.

Usage:
    python3 fetch_artifacts_data.py [--spec openapi-spec.json] [--db artifacts_game_data.db]
"""

import argparse
import datetime
import json
import logging
import sqlite3
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S"
)
logger = logging.getLogger("artifacts_exporter")

DEFAULT_SPEC_PATH = "openapi-spec.json"
DEFAULT_DB_PATH = "artifacts_game_data.db"
DEFAULT_BASE_URL = "https://api.artifactsmmo.com"
DEFAULT_PAGE_SIZE = 100

ENTITY_CONFIGS = {
    "maps": {
        "endpoint": "/maps",
        "table": "maps",
        "primary_key": "map_id",
        "create_sql": """
            CREATE TABLE IF NOT EXISTS maps (
                map_id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                skin TEXT NOT NULL,
                x INTEGER NOT NULL,
                y INTEGER NOT NULL,
                layer TEXT NOT NULL,
                access TEXT,
                interactions TEXT,
                raw_json TEXT NOT NULL
            );
        """,
        "indexes": [
            "CREATE INDEX IF NOT EXISTS idx_maps_coords ON maps(layer, x, y);",
            "CREATE INDEX IF NOT EXISTS idx_maps_name ON maps(name);"
        ],
        "map_row": lambda d: (
            d.get("map_id"),
            d.get("name"),
            d.get("skin"),
            d.get("x"),
            d.get("y"),
            d.get("layer"),
            json.dumps(d.get("access")) if d.get("access") is not None else None,
            json.dumps(d.get("interactions")) if d.get("interactions") is not None else None,
            json.dumps(d)
        ),
        "insert_sql": """
            INSERT OR REPLACE INTO maps (map_id, name, skin, x, y, layer, access, interactions, raw_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
        """
    },
    "items": {
        "endpoint": "/items",
        "table": "items",
        "primary_key": "code",
        "create_sql": """
            CREATE TABLE IF NOT EXISTS items (
                code TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                level INTEGER NOT NULL,
                type TEXT NOT NULL,
                subtype TEXT NOT NULL,
                description TEXT,
                tradeable INTEGER NOT NULL,
                recyclable INTEGER NOT NULL,
                conditions TEXT,
                effects TEXT,
                craft TEXT,
                raw_json TEXT NOT NULL
            );
        """,
        "indexes": [
            "CREATE INDEX IF NOT EXISTS idx_items_type_level ON items(type, level);",
            "CREATE INDEX IF NOT EXISTS idx_items_subtype ON items(subtype);",
            "CREATE INDEX IF NOT EXISTS idx_items_name ON items(name);"
        ],
        "map_row": lambda d: (
            d.get("code"),
            d.get("name"),
            d.get("level"),
            d.get("type"),
            d.get("subtype"),
            d.get("description"),
            1 if d.get("tradeable") else 0,
            1 if d.get("recyclable") else 0,
            json.dumps(d.get("conditions")) if d.get("conditions") is not None else None,
            json.dumps(d.get("effects")) if d.get("effects") is not None else None,
            json.dumps(d.get("craft")) if d.get("craft") is not None else None,
            json.dumps(d)
        ),
        "insert_sql": """
            INSERT OR REPLACE INTO items (code, name, level, type, subtype, description, tradeable, recyclable, conditions, effects, craft, raw_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """
    },
    "monsters": {
        "endpoint": "/monsters",
        "table": "monsters",
        "primary_key": "code",
        "create_sql": """
            CREATE TABLE IF NOT EXISTS monsters (
                code TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                level INTEGER NOT NULL,
                type TEXT NOT NULL,
                hp INTEGER NOT NULL,
                attack_fire INTEGER NOT NULL,
                attack_earth INTEGER NOT NULL,
                attack_water INTEGER NOT NULL,
                attack_air INTEGER NOT NULL,
                res_fire INTEGER NOT NULL,
                res_earth INTEGER NOT NULL,
                res_water INTEGER NOT NULL,
                res_air INTEGER NOT NULL,
                critical_strike INTEGER NOT NULL,
                initiative INTEGER NOT NULL,
                min_gold INTEGER NOT NULL,
                max_gold INTEGER NOT NULL,
                effects TEXT,
                drops TEXT,
                raw_json TEXT NOT NULL
            );
        """,
        "indexes": [
            "CREATE INDEX IF NOT EXISTS idx_monsters_level ON monsters(level);",
            "CREATE INDEX IF NOT EXISTS idx_monsters_type ON monsters(type);",
            "CREATE INDEX IF NOT EXISTS idx_monsters_name ON monsters(name);"
        ],
        "map_row": lambda d: (
            d.get("code"),
            d.get("name"),
            d.get("level"),
            d.get("type"),
            d.get("hp"),
            d.get("attack_fire"),
            d.get("attack_earth"),
            d.get("attack_water"),
            d.get("attack_air"),
            d.get("res_fire"),
            d.get("res_earth"),
            d.get("res_water"),
            d.get("res_air"),
            d.get("critical_strike"),
            d.get("initiative"),
            d.get("min_gold"),
            d.get("max_gold"),
            json.dumps(d.get("effects")) if d.get("effects") is not None else None,
            json.dumps(d.get("drops")) if d.get("drops") is not None else None,
            json.dumps(d)
        ),
        "insert_sql": """
            INSERT OR REPLACE INTO monsters (
                code, name, level, type, hp, attack_fire, attack_earth, attack_water, attack_air,
                res_fire, res_earth, res_water, res_air, critical_strike, initiative,
                min_gold, max_gold, effects, drops, raw_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """
    },
    "npcs": {
        "endpoint": "/npcs/details",
        "table": "npcs",
        "primary_key": "code",
        "create_sql": """
            CREATE TABLE IF NOT EXISTS npcs (
                code TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                description TEXT,
                type TEXT NOT NULL,
                items TEXT,
                raw_json TEXT NOT NULL
            );
        """,
        "indexes": [
            "CREATE INDEX IF NOT EXISTS idx_npcs_type ON npcs(type);",
            "CREATE INDEX IF NOT EXISTS idx_npcs_name ON npcs(name);"
        ],
        "map_row": lambda d: (
            d.get("code"),
            d.get("name"),
            d.get("description"),
            d.get("type"),
            json.dumps(d.get("items")) if d.get("items") is not None else None,
            json.dumps(d)
        ),
        "insert_sql": """
            INSERT OR REPLACE INTO npcs (code, name, description, type, items, raw_json)
            VALUES (?, ?, ?, ?, ?, ?);
        """
    },
    "resources": {
        "endpoint": "/resources",
        "table": "resources",
        "primary_key": "code",
        "create_sql": """
            CREATE TABLE IF NOT EXISTS resources (
                code TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                skill TEXT NOT NULL,
                level INTEGER NOT NULL,
                drops TEXT,
                raw_json TEXT NOT NULL
            );
        """,
        "indexes": [
            "CREATE INDEX IF NOT EXISTS idx_resources_skill_level ON resources(skill, level);",
            "CREATE INDEX IF NOT EXISTS idx_resources_name ON resources(name);"
        ],
        "map_row": lambda d: (
            d.get("code"),
            d.get("name"),
            d.get("skill"),
            d.get("level"),
            json.dumps(d.get("drops")) if d.get("drops") is not None else None,
            json.dumps(d)
        ),
        "insert_sql": """
            INSERT OR REPLACE INTO resources (code, name, skill, level, drops, raw_json)
            VALUES (?, ?, ?, ?, ?, ?);
        """
    },
    "tasks": {
        "endpoint": "/tasks/list",
        "table": "tasks",
        "primary_key": "code",
        "create_sql": """
            CREATE TABLE IF NOT EXISTS tasks (
                code TEXT PRIMARY KEY,
                level INTEGER NOT NULL,
                type TEXT NOT NULL,
                min_quantity INTEGER NOT NULL,
                max_quantity INTEGER NOT NULL,
                skill TEXT,
                rewards TEXT,
                raw_json TEXT NOT NULL
            );
        """,
        "indexes": [
            "CREATE INDEX IF NOT EXISTS idx_tasks_type_level ON tasks(type, level);",
            "CREATE INDEX IF NOT EXISTS idx_tasks_skill ON tasks(skill);"
        ],
        "map_row": lambda d: (
            d.get("code"),
            d.get("level"),
            d.get("type"),
            d.get("min_quantity"),
            d.get("max_quantity"),
            d.get("skill"),
            json.dumps(d.get("rewards")) if d.get("rewards") is not None else None,
            json.dumps(d)
        ),
        "insert_sql": """
            INSERT OR REPLACE INTO tasks (code, level, type, min_quantity, max_quantity, skill, rewards, raw_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?);
        """
    }
}

METADATA_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS metadata (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
"""

def load_openapi_spec(spec_path: str) -> Dict[str, Any]:
    """Loads and validates the OpenAPI spec from JSON file."""
    path = Path(spec_path)
    if not path.is_file():
        logger.error(f"OpenAPI spec file not found at: {path.absolute()}")
        sys.exit(1)
    
    with open(path, "r", encoding="utf-8") as f:
        try:
            spec = json.load(f)
            info = spec.get("info", {})
            logger.info(f"Loaded OpenAPI Spec: '{info.get('title')}' (v{info.get('version')})")
            return spec
        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON in spec file: {e}")
            sys.exit(1)

def fetch_page_with_retry(url: str, max_retries: int = 5, backoff_factor: float = 1.0) -> Dict[str, Any]:
    """Fetches a URL with HTTP GET, handling retries and rate limits."""
    headers = {
        "Accept": "application/json",
        "User-Agent": "ArtifactsDataExporter/1.0"
    }
    req = urllib.request.Request(url, headers=headers)

    for attempt in range(1, max_retries + 1):
        try:
            with urllib.request.urlopen(req, timeout=15) as response:
                body = response.read().decode("utf-8")
                return json.loads(body)
        except urllib.error.HTTPError as e:
            if e.code == 429: # Too Many Requests
                wait_time = backoff_factor * (2 ** (attempt - 1)) + 0.5
                logger.warning(f"Rate limited (429). Retrying in {wait_time:.1f}s (Attempt {attempt}/{max_retries})...")
                time.sleep(wait_time)
            elif e.code >= 500:
                wait_time = backoff_factor * (2 ** (attempt - 1))
                logger.warning(f"Server error ({e.code}). Retrying in {wait_time:.1f}s (Attempt {attempt}/{max_retries})...")
                time.sleep(wait_time)
            else:
                logger.error(f"HTTP Error {e.code} for URL: {url}")
                raise
        except Exception as e:
            if attempt == max_retries:
                logger.error(f"Failed to fetch {url} after {max_retries} attempts: {e}")
                raise
            wait_time = backoff_factor * (2 ** (attempt - 1))
            logger.warning(f"Fetch error: {e}. Retrying in {wait_time:.1f}s (Attempt {attempt}/{max_retries})...")
            time.sleep(wait_time)

    raise RuntimeError(f"Unable to fetch {url} after {max_retries} retries")

def init_db(db_path: str) -> sqlite3.Connection:
    """Initializes SQLite database tables and indexes."""
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    
    with conn:
        conn.execute(METADATA_TABLE_SQL)
        for name, config in ENTITY_CONFIGS.items():
            conn.execute(config["create_sql"])
            for idx_sql in config["indexes"]:
                conn.execute(idx_sql)
            
    logger.info(f"Initialized SQLite database at: {Path(db_path).absolute()}")
    return conn

def fetch_and_store_entity(conn: sqlite3.Connection, base_url: str, entity_name: str, page_size: int = 100):
    """Fetches all pages for a specific entity type and inserts into SQLite."""
    config = ENTITY_CONFIGS[entity_name]
    endpoint = config["endpoint"]
    table_name = config["table"]
    
    page = 1
    total_items = 0
    total_pages = 1
    start_time = time.time()
    
    logger.info(f"Starting fetch for '{entity_name}' from {endpoint}...")
    
    while page <= total_pages:
        url = f"{base_url.rstrip('/')}{endpoint}?page={page}&size={page_size}"
        data = fetch_page_with_retry(url)
        
        items = data.get("data", [])
        total_items = data.get("total", len(items))
        total_pages = data.get("pages", 1)
        
        rows = [config["map_row"](item) for item in items]
        
        with conn:
            conn.executemany(config["insert_sql"], rows)
            
        logger.info(f"[{entity_name}] Page {page}/{total_pages} - Stored {len(rows)} items (Total progress: {min(page * page_size, total_items)}/{total_items})")
        page += 1
        time.sleep(0.1) # Politeness delay
        
    elapsed = time.time() - start_time
    logger.info(f"Completed '{entity_name}': {total_items} records saved into table '{table_name}' in {elapsed:.2f}s.")

def update_metadata(conn: sqlite3.Connection, spec_version: str, entity_counts: Dict[str, int]):
    """Saves sync execution metadata."""
    now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
    meta_entries = [
        ("last_synced_at", now_iso),
        ("openapi_version", spec_version),
        ("entity_counts", json.dumps(entity_counts))
    ]
    with conn:
        conn.executemany(
            "INSERT OR REPLACE INTO metadata (key, value, updated_at) VALUES (?, ?, ?);",
            [(k, v, now_iso) for k, v in meta_entries]
        )

def main():
    parser = argparse.ArgumentParser(
        description="Fetch Artifacts MMO maps, items, monsters, npcs, resources, and tasks into SQLite based on OpenAPI spec."
    )
    parser.add_argument("--spec", default=DEFAULT_SPEC_PATH, help=f"Path to OpenAPI spec JSON file (default: {DEFAULT_SPEC_PATH})")
    parser.add_argument("--db", default=DEFAULT_DB_PATH, help=f"Path to output SQLite database file (default: {DEFAULT_DB_PATH})")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL, help=f"Base URL for Artifacts API (default: {DEFAULT_BASE_URL})")
    parser.add_argument("--page-size", type=int, default=DEFAULT_PAGE_SIZE, help=f"Pagination page size (default: {DEFAULT_PAGE_SIZE})")
    parser.add_argument(
        "--entities",
        default="all",
        help="Comma-separated list of entities to fetch (maps,items,monsters,npcs,resources,tasks) or 'all'"
    )
    
    args = parser.parse_args()
    
    spec = load_openapi_spec(args.spec)
    spec_version = spec.get("info", {}).get("version", "unknown")
    
    selected_entities = list(ENTITY_CONFIGS.keys())
    if args.entities != "all":
        requested = [e.strip().lower() for e in args.entities.split(",")]
        selected_entities = [e for e in requested if e in ENTITY_CONFIGS]
        if not selected_entities:
            logger.error(f"No valid entities selected. Available options: {list(ENTITY_CONFIGS.keys())}")
            sys.exit(1)
            
    logger.info(f"Target entities to process: {selected_entities}")
    conn = init_db(args.db)
    
    entity_counts = {}
    total_start = time.time()
    
    for entity in selected_entities:
        fetch_and_store_entity(conn, args.base_url, entity, args.page_size)
        cursor = conn.cursor()
        cursor.execute(f"SELECT COUNT(*) FROM {ENTITY_CONFIGS[entity]['table']}")
        entity_counts[entity] = cursor.fetchone()[0]
        
    update_metadata(conn, spec_version, entity_counts)
    conn.close()
    
    total_elapsed = time.time() - total_start
    logger.info("=" * 60)
    logger.info(f"ALL ENTITIES SUCCESSFULLY EXPORTED TO {Path(args.db).absolute()}")
    logger.info(f"Total time elapsed: {total_elapsed:.2f} seconds")
    logger.info("Summary of exported records:")
    for entity, count in entity_counts.items():
        logger.info(f"  - {entity:10s}: {count:5d} records")
    logger.info("=" * 60)

if __name__ == "__main__":
    main()
