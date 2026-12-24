"""
Opens pages in Microsoft Edge without showing a window ("headless").

tools/take_screenshots.py uses it for the README pictures, and
tests/test_phone_layout.py uses it to measure the page like a real browser does.
"""

import os
import subprocess
from pathlib import Path

EDGE_TIMEOUT_SECONDS = 60


def find_edge() -> Path | None:
    """Returns the path of msedge.exe, or None when Edge is not installed."""
    for variable_name in ("ProgramFiles(x86)", "ProgramFiles"):
        edge_path = Path(os.environ.get(variable_name, "")) / "Microsoft/Edge/Application/msedge.exe"
        if edge_path.is_file():
            return edge_path
    return None


def run_hidden_edge(url: str, profile_folder: Path, page_time_milliseconds: int, extra_options: list[str]) -> str:
    """
    Opens the address, lets the page run for the given time, and returns what Edge prints.
    The profile folder keeps this Edge apart from the user's own Edge.
    """
    result = subprocess.run(
        [
            str(find_edge()), "--headless=new", "--disable-gpu", "--no-first-run",
            f"--user-data-dir={profile_folder}",
            f"--virtual-time-budget={page_time_milliseconds}",
            *extra_options, url,
        ],
        capture_output=True, timeout=EDGE_TIMEOUT_SECONDS,
    )
    return result.stdout.decode("utf-8", errors="replace")
