"""
Tests for the page layout on a phone: long file names and the board's buttons
must not run off the screen (app/static/style.css and app/static/app.js).

Only a real browser can measure a layout. So this test starts the real app on
a free port and opens it in Microsoft Edge without a window ("headless").
Edge cannot make its own window as narrow as a phone, so a small test page
shows the app inside a frame that is as wide as a phone. A script in that page
measures the app and writes what it found into the page, and we read it.
The test is skipped on a computer without Edge.
"""

import html
import json
import os
import re
import subprocess
import threading
from pathlib import Path

import pytest
from flask import session
from waitress.server import create_server

import auth

PHONE_WIDTH_PIXELS = 375
EDGE_TIMEOUT_SECONDS = 60
# How long the page may run before Edge prints it.
PAGE_TIME_MILLISECONDS = 8000

LONG_NAMES = {
    "without spaces": "a1b2c3d4" * 20 + ".jpeg",
    "with spaces": "holiday photo from the beach " * 6 + "end.jpeg",
    "in Chinese": "\u6d4b\u8bd5\u6587\u4ef6" * 20 + ".jpeg",
}

MEASURING_PAGE = """<!DOCTYPE html>
<iframe id="phone" src="/" style="width:PHONE_WIDTHpx;height:800px;border:0"></iframe>
<pre id="report"></pre>
<script>
const phone = document.getElementById("phone").contentWindow;
const longName = LONG_NAME;

function measure() {
  const find = (selector) => phone.document.querySelector(selector);
  const edges = (selector) => {
    const box = find(selector).getBoundingClientRect();
    return { left: box.left, right: box.right };
  };
  const toast = find(".toast");
  return {
    screenWidth: phone.document.documentElement.clientWidth,
    pageWidth: phone.document.documentElement.scrollWidth,
    fileRow: edges(".file-row"),
    fileName: edges(".file-name"),
    fileActions: edges(".file-actions"),
    uploadItem: edges(".upload-item"),
    uploadPercent: edges(".upload-percent"),
    toast: edges(".toast"),
    board: edges(".composer"),
    saveButton: edges("#save-board-button"),
    toastTextFits: toast.scrollWidth <= toast.clientWidth,
  };
}

const waitForFileRow = setInterval(() => {
  if (!phone.document.querySelector(".file-row")) return;
  clearInterval(waitForFileRow);
  // Show an upload in progress and the "Shared ..." message, with the app's own functions.
  phone.document.getElementById("upload-list").append(phone.makeUploadItem([{ name: longName }]).item);
  phone.showToast("Shared " + longName);
  document.getElementById("report").textContent = JSON.stringify(measure());
}, 100);
</script>"""


def find_edge() -> Path | None:
    for variable_name in ("ProgramFiles(x86)", "ProgramFiles"):
        edge_path = Path(os.environ.get(variable_name, "")) / "Microsoft/Edge/Application/msedge.exe"
        if edge_path.is_file():
            return edge_path
    return None


def open_in_edge(url: str, profile_folder: Path) -> str:
    """Opens the address in a hidden Edge and returns the page's final HTML."""
    result = subprocess.run(
        [
            str(find_edge()), "--headless=new", "--disable-gpu", "--no-first-run",
            f"--user-data-dir={profile_folder}",
            f"--virtual-time-budget={PAGE_TIME_MILLISECONDS}",
            "--dump-dom", url,
        ],
        capture_output=True, timeout=EDGE_TIMEOUT_SECONDS,
    )
    return result.stdout.decode("utf-8", errors="replace")


@pytest.fixture
def measure_phone_page(flask_app, file_store, tmp_path):
    """Returns a function that shares a file with this name and measures the phone page."""
    shared_name = ""

    @flask_app.get("/measure-phone")
    def show_measuring_page():
        auth.mark_logged_in(session)
        page = MEASURING_PAGE.replace("PHONE_WIDTH", str(PHONE_WIDTH_PIXELS))
        return page.replace("LONG_NAME", json.dumps(shared_name))

    # Port 0 asks Windows for any free port, so a running LAN Share is not disturbed.
    server = create_server(flask_app, host="127.0.0.1", port=0)
    threading.Thread(target=server.run, daemon=True).start()

    def measure(file_name: str) -> dict:
        nonlocal shared_name
        shared_name = file_name
        (file_store.uploads_folder / file_name).write_bytes(b"not a real picture")
        final_html = open_in_edge(f"http://127.0.0.1:{server.effective_port}/measure-phone", tmp_path / "edge")
        report = re.search(r'<pre id="report">(.+?)</pre>', final_html, re.DOTALL)
        assert report, "The page did not finish. Edge returned:\n" + final_html[:2000]
        return json.loads(html.unescape(report.group(1)))

    yield measure
    server.close()


@pytest.mark.skipif(find_edge() is None, reason="Microsoft Edge is not installed")
@pytest.mark.parametrize("file_name", LONG_NAMES.values(), ids=LONG_NAMES.keys())
def test_long_file_name_stays_on_the_phone_screen(measure_phone_page, file_name):
    found = measure_phone_page(file_name)
    screen_width = found["screenWidth"]

    assert found["pageWidth"] <= screen_width, "the page can be scrolled sideways"
    assert found["fileName"]["right"] <= found["fileActions"]["left"], "the name runs under the buttons"
    assert found["fileActions"]["right"] <= found["fileRow"]["right"], "the buttons are pushed out of the row"
    assert found["uploadPercent"]["right"] <= found["uploadItem"]["right"], "the upload percent is pushed out"
    assert found["toast"]["left"] >= 0 and found["toast"]["right"] <= screen_width, "the message is off the screen"
    assert found["saveButton"]["right"] <= found["board"]["right"], "the Save button sticks out of the board"
    assert found["toastTextFits"], "the message text runs out of its box"
