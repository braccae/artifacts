"""
Artifacts MMO TUI Dashboard & Parallel Execution Orchestrator
-------------------------------------------------------------
Provides a thread-safe multi-character tracker and a real-time tiled TUI dashboard
using Rich to execute and monitor multiple character scripts in parallel.
"""

import math
import os
import re
import threading
import time
from collections import deque
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple, Union

from wrapper import register_tracker_callback

try:
    from rich.console import Console
    from rich.layout import Layout
    from rich.live import Live
    from rich.panel import Panel
    from rich.progress import BarColumn, Progress, TextColumn
    from rich.table import Table
    from rich.text import Text
    RICH_AVAILABLE = True
except ImportError:
    RICH_AVAILABLE = False


class CharacterTracker:
    """Thread-safe state container for a running character task."""

    def __init__(self, name: str, task: str = "Idle"):
        self.name = name
        self.task = task
        self.status = "Initializing..."
        self.location = "(0, 0)"
        self.hp_str = "N/A"
        self.cooldown_remaining = 0.0
        self.cooldown_total = 0.0
        self.inventory_summary = "Empty"
        self.logs = deque(maxlen=6)
        self.is_active = True
        self.error: Optional[str] = None
        self.lock = threading.Lock()

    def update(
        self,
        status: Optional[str] = None,
        location: Optional[str] = None,
        hp_str: Optional[str] = None,
        cooldown_remaining: Optional[float] = None,
        cooldown_total: Optional[float] = None,
        inventory_summary: Optional[str] = None,
        log_msg: Optional[str] = None,
        is_active: Optional[bool] = None,
        error: Optional[str] = None
    ) -> None:
        with self.lock:
            if status is not None:
                self.status = status
            if location is not None:
                self.location = location
            if hp_str is not None:
                self.hp_str = hp_str
            if cooldown_remaining is not None:
                self.cooldown_remaining = max(0.0, cooldown_remaining)
            if cooldown_total is not None:
                self.cooldown_total = cooldown_total
            if inventory_summary is not None:
                self.inventory_summary = inventory_summary
            if log_msg:
                timestamp = time.strftime("%H:%M:%S")
                self.logs.append(f"[{timestamp}] {log_msg}")
            if is_active is not None:
                self.is_active = is_active
            if error is not None:
                self.error = error

    def snapshot(self) -> Dict[str, Any]:
        with self.lock:
            return {
                "name": self.name,
                "task": self.task,
                "status": self.status,
                "location": self.location,
                "hp_str": self.hp_str,
                "cooldown_remaining": self.cooldown_remaining,
                "cooldown_total": self.cooldown_total,
                "inventory_summary": self.inventory_summary,
                "logs": list(self.logs),
                "is_active": self.is_active,
                "error": self.error
            }


# Global registry of character trackers
_TRACKERS: Dict[str, CharacterTracker] = {}
_TRACKERS_LOCK = threading.Lock()


def get_tracker(name: str, task: str = "Idle") -> CharacterTracker:
    name_key = name.lower()
    with _TRACKERS_LOCK:
        if name_key not in _TRACKERS:
            _TRACKERS[name_key] = CharacterTracker(name, task)
        elif task != "Idle":
            _TRACKERS[name_key].task = task
        return _TRACKERS[name_key]


def clear_trackers():
    with _TRACKERS_LOCK:
        _TRACKERS.clear()


# Callback hook registered into wrapper.py for live status updates
def tui_status_callback(char_name: str, **kwargs):
    tracker = get_tracker(char_name)
    tracker.update(**kwargs)

register_tracker_callback(tui_status_callback)


def build_character_panel(data: Dict[str, Any]) -> Panel:
    """Builds a styled Rich Panel for a single character's tiled column."""
    name = data["name"]
    task = data["task"]
    status = data["status"]
    location = data["location"]
    hp_str = data["hp_str"]
    inv_summary = data["inventory_summary"]
    cd_rem = data["cooldown_remaining"]
    logs = data["logs"]
    is_active = data["is_active"]
    error = data["error"]

    # Header style
    if error:
        border_style = "red"
        status_style = "bold red"
    elif not is_active:
        border_style = "dim green"
        status_style = "dim white"
    elif cd_rem > 0:
        border_style = "yellow"
        status_style = "bold yellow"
    elif "Fight" in status or "Win" in status:
        border_style = "bold green"
        status_style = "bold green"
    elif "Craft" in status or "Cook" in status:
        border_style = "cyan"
        status_style = "bold cyan"
    elif "Mine" in status or "Chop" in status or "Gather" in status:
        border_style = "magenta"
        status_style = "bold magenta"
    else:
        border_style = "blue"
        status_style = "bold blue"

    content = []
    content.append(f"[bold white]Task:[/bold white] [bold cyan]{task}[/bold cyan]")
    content.append(f"[bold white]Status:[/bold white] [{status_style}]{status}[/{status_style}]")
    content.append(f"[bold white]HP:[/bold white] [bold green]{hp_str}[/bold green]")
    content.append(f"[bold white]Location:[/bold white] [bold white]{location}[/bold white]")
    content.append(f"[bold white]Inventory:[/bold white] [dim cyan]{inv_summary}[/dim cyan]")

    # Cooldown indicator
    if cd_rem > 0:
        bar_len = 10
        pct = max(0.0, min(1.0, cd_rem / max(1.0, data["cooldown_total"] or cd_rem)))
        filled = int(round(bar_len * (1.0 - pct)))
        bar_str = "█" * filled + "░" * (bar_len - filled)
        content.append(f"[bold yellow]Cooldown:[/bold yellow] {cd_rem:.1f}s [{bar_str}]")
    else:
        content.append("[dim white]Cooldown: Ready[/dim white]")

    content.append("\n[bold dim white]── Action Log ──[/bold dim white]")
    if logs:
        for line in logs[-5:]:
            content.append(f"[dim white]{line}[/dim white]")
    else:
        content.append("[dim white]Waiting for events...[/dim white]")

    panel_title = f" [bold yellow]{name}[/bold yellow] ([bold cyan]{task}[/bold cyan]) "
    return Panel(
        "\n".join(content),
        title=panel_title,
        border_style=border_style,
        padding=(0, 1)
    )


def build_tui_layout(trackers: List[CharacterTracker]) -> Layout:
    """Builds the main TUI grid layout with header, tiled character row, and footer."""
    layout = Layout()
    layout.split_column(
        Layout(name="header", size=3),
        Layout(name="body"),
        Layout(name="footer", size=3)
    )

    header_text = Text("⚔ Artifacts MMO - Parallel Character Automation Dashboard ⚔", style="bold magenta", justify="center")
    layout["header"].update(Panel(header_text, border_style="cyan"))

    # Tiled row for characters
    snapshots = [t.snapshot() for t in trackers]
    if snapshots:
        row_layouts = [Layout(name=f"char_{i}") for i in range(len(snapshots))]
        layout["body"].split_row(*row_layouts)
        for i, snap in enumerate(snapshots):
            layout["body"][f"char_{i}"].update(build_character_panel(snap))
    else:
        layout["body"].update(Panel("No active character tasks.", border_style="red"))

    footer_text = Text("Running tasks concurrently across account characters | Press Ctrl+C to stop all workers", style="dim white", justify="center")
    layout["footer"].update(Panel(footer_text, border_style="blue"))

    return layout


def run_parallel_dashboard(
    character_tasks: List[Tuple[str, str, Callable, dict]]
) -> None:
    """
    Executes multiple character functions in parallel threads and displays a live TUI dashboard.

    Args:
        character_tasks: List of tuples -> (char_name, task_title, target_func, func_kwargs)
        Example:
            [
                ("baji", "Chickens", chickens, {"loops": 5}),
                ("chogi", "Copper Mining", copper, {"bars": 5}),
                ("pants", "Ash Wood", ash, {"planks": 5})
            ]
    """
    clear_trackers()
    trackers = []
    threads = []

    for name, title, func, kwargs in character_tasks:
        tracker = get_tracker(name, title)
        trackers.append(tracker)

        # Build kwarg copy ensuring 'name' is passed to target function
        call_kwargs = dict(kwargs)
        call_kwargs["name"] = name

        def make_runner(t: CharacterTracker, f: Callable, kw: dict):
            def runner():
                try:
                    t.update(status="Starting task...", is_active=True)
                    f(**kw)
                    t.update(status="Completed!", is_active=False, cooldown_remaining=0.0)
                except Exception as e:
                    t.update(status=f"Error: {e}", error=str(e), is_active=False)
            return runner

        thread = threading.Thread(
            target=make_runner(tracker, func, call_kwargs),
            name=f"Worker-{name}"
        )
        threads.append(thread)

    # Start all character worker threads in parallel
    for thread in threads:
        thread.start()

    # Render TUI Dashboard if Rich is available
    if RICH_AVAILABLE:
        console = Console()
        try:
            with Live(build_tui_layout(trackers), console=console, refresh_per_second=4, screen=False) as live:
                while any(t.is_alive() for t in threads):
                    for tracker in trackers:
                        snap = tracker.snapshot()
                        if snap["cooldown_remaining"] > 0:
                            tracker.update(cooldown_remaining=max(0.0, snap["cooldown_remaining"] - 0.25))

                    live.update(build_tui_layout(trackers))
                    time.sleep(0.25)
                live.update(build_tui_layout(trackers))
        except KeyboardInterrupt:
            console.print("\n[bold red]Stopping all character automation workers...[/bold red]")
    else:
        print("Rich TUI not available. Running threads in console mode...")
        try:
            while any(t.is_alive() for t in threads):
                time.sleep(1.0)
        except KeyboardInterrupt:
            print("\nStopping workers...")

    for thread in threads:
        thread.join()

    print("\n============================================================")
    print("All parallel character tasks completed!")
    print("============================================================")
