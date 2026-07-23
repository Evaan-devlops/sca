"""One-file FastAPI tool for Omnibug screenshots on macOS and Windows.

Prerequisites:
  1. Google Chrome is installed and Omnibug is enabled in the active profile.
  2. macOS: grant Accessibility and Screen Recording permission to Python's host.
  3. Windows: install pywinauto and Pillow.

Run:
    python3 omnibug_screenshot_tool.py

Call:
    curl -X POST http://127.0.0.1:8010/screenshot \
      -H 'Content-Type: application/json' \
      -d '{"url":"http://127.0.0.1:8000/"}' \
      --output omnibug.png
"""

from __future__ import annotations

import asyncio
import os
import platform
import subprocess
import tempfile
import time
from pathlib import Path
from urllib.parse import urlparse

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field


app = FastAPI(
    title="Omnibug Screenshot Tool",
    version="1.0.0",
    description=(
        "Opens a URL in Chrome, opens Omnibug in DevTools, performs Empty Cache "
        "and Hard Reload, waits for the page and Omnibug, and returns a PNG."
    ),
)
_capture_lock = asyncio.Lock()

# EDIT THIS VALUE to change how long Omnibug is allowed to finish rendering
# after Chrome reports that Empty Cache and Hard Reload has completed.
DEFAULT_POST_RELOAD_WAIT_SECONDS = 2.0


class ScreenshotRequest(BaseModel):
    url: str
    wait_seconds: float = Field(
        default=DEFAULT_POST_RELOAD_WAIT_SECONDS, ge=0.0, le=30.0
    )


def _run_applescript(script: str, *arguments: str, timeout: float = 30.0) -> str:
    command = ["osascript", "-e", script, *arguments]
    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )
    if result.returncode != 0:
        message = result.stderr.strip() or result.stdout.strip()
        if "not allowed assistive access" in message.lower() or "-1719" in message:
            raise RuntimeError(
                "macOS denied UI automation. Enable Accessibility permission for "
                "the app that runs Python in System Settings > Privacy & Security."
            )
        raise RuntimeError(f"AppleScript failed: {message}")
    return result.stdout.strip()


def _open_chrome_window(url: str) -> int:
    script = r'''
on run argv
    set targetURL to item 1 of argv
    tell application "Google Chrome"
        activate
        set createdWindow to make new window
        set URL of active tab of createdWindow to targetURL
        set index of createdWindow to 1
        return id of createdWindow
    end tell
end run
'''
    return int(_run_applescript(script, url))


def _wait_until_loaded(window_id: int, timeout: float = 30.0) -> None:
    script = r'''
on run argv
    set wantedId to (item 1 of argv) as integer
    tell application "Google Chrome"
        repeat with chromeWindow in windows
            if id of chromeWindow is wantedId then
                return loading of active tab of chromeWindow
            end if
        end repeat
    end tell
    error "Chrome window no longer exists"
end run
'''
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        loading = _run_applescript(script, str(window_id), timeout=5.0).lower()
        if loading == "false":
            return
        time.sleep(0.05)
    raise RuntimeError("The page did not finish loading within 30 seconds.")


def _open_omnibug_and_hard_reload(window_id: int) -> None:
    script = r'''
on pressElementContaining(chromeProcess, wantedText)
    tell application "System Events"
        tell chromeProcess
            set allItems to entire contents of front window
            repeat with currentItem in allItems
                set matched to false
                try
                    if ((name of currentItem) as text) contains wantedText then ¬
                        set matched to true
                end try
                if matched is false then
                    try
                        if ((description of currentItem) as text) contains wantedText then ¬
                            set matched to true
                    end try
                end if
                if matched then
                    try
                        perform action "AXPress" of currentItem
                        return true
                    on error
                        try
                            click currentItem
                            return true
                        end try
                    end try
                end if
            end repeat
        end tell
    end tell
    return false
end pressElementContaining

on run argv
    set wantedId to (item 1 of argv) as integer

    tell application "Google Chrome"
        activate
        repeat with chromeWindow in windows
            if id of chromeWindow is wantedId then
                set index of chromeWindow to 1
                exit repeat
            end if
        end repeat
    end tell

    tell application "System Events"
        if UI elements enabled is false then
            error number -1719
        end if
        tell process "Google Chrome"
            set frontmost to true

            -- This opens DevTools and gives it focus. No command-menu shortcut is
            -- sent while the webpage has focus, so Chrome Print cannot open.
            keystroke "i" using {command down, option down}
            delay 0.25

            -- Omnibug is a DevTools panel, not a command. Press its actual tab.
            set openedOmnibug to false
            repeat 8 times
                set openedOmnibug to my pressElementContaining(it, "Omnibug")
                if openedOmnibug then exit repeat
                delay 0.05
            end repeat
            if openedOmnibug is false then
                -- Narrow DevTools windows place extension panels under More tabs.
                repeat 30 times
                    set openedOverflow to my pressElementContaining(it, "More tabs")
                    if openedOverflow is false then ¬
                        set openedOverflow to my pressElementContaining(it, "More panels")
                    if openedOverflow is false then ¬
                        set openedOverflow to my pressElementContaining(it, "More")
                    delay 0.05
                    set openedOmnibug to my pressElementContaining(it, "Omnibug")
                    if openedOmnibug then exit repeat
                    key code 53
                    delay 0.1
                end repeat
            end if
            if openedOmnibug is false then
                error "The Omnibug DevTools panel was not found. Verify that Omnibug is enabled in the active Chrome profile."
            end if
            -- Chrome exposes this operation only from the Reload button's menu.
            -- Control-click is the macOS equivalent of the tested right-click.
            set openedReloadMenu to false
            set allItems to entire contents of front window
            repeat with currentItem in allItems
                set itemName to ""
                try
                    set itemName to (name of currentItem) as text
                end try
                if itemName is "Reload" or itemName contains "Reload this page" then
                    key down control
                    click currentItem
                    key up control
                    set openedReloadMenu to true
                    exit repeat
                end if
            end repeat
            if openedReloadMenu is false then error "Chrome Reload button was not found."
            set selectedReload to false
            repeat 8 times
                set selectedReload to my pressElementContaining(it, "Empty Cache and Hard Reload")
                if selectedReload then exit repeat
                delay 0.05
            end repeat
            if selectedReload is false then ¬
                error "Empty Cache and Hard Reload was not found in Chrome's Reload menu."
        end tell
    end tell
end run
'''
    _run_applescript(script, str(window_id), timeout=15.0)


def _window_bounds(window_id: int) -> tuple[int, int, int, int]:
    script = r'''
on run argv
    set wantedId to (item 1 of argv) as integer
    tell application "Google Chrome"
        activate
        repeat with chromeWindow in windows
            if id of chromeWindow is wantedId then
                set index of chromeWindow to 1
                set windowBounds to bounds of chromeWindow
                return ((item 1 of windowBounds) as text) & "," & ¬
                    ((item 2 of windowBounds) as text) & "," & ¬
                    ((item 3 of windowBounds) as text) & "," & ¬
                    ((item 4 of windowBounds) as text)
            end if
        end repeat
    end tell
    error "Chrome window no longer exists"
end run
'''
    left, top, right, bottom = (
        int(value) for value in _run_applescript(script, str(window_id)).split(",")
    )
    return left, top, right - left, bottom - top


def _capture_chrome_window(window_id: int) -> bytes:
    left, top, width, height = _window_bounds(window_id)
    with tempfile.TemporaryDirectory(prefix="omnibug-shot-") as directory:
        output = Path(directory) / "omnibug.png"
        result = subprocess.run(
            [
                "screencapture",
                "-x",  # no shutter sound
                f"-R{left},{top},{width},{height}",
                str(output),
            ],
            capture_output=True,
            text=True,
            timeout=15.0,
            check=False,
        )
        if result.returncode != 0 or not output.is_file():
            raise RuntimeError(
                "Could not capture the Chrome window. Enable Screen Recording "
                "permission for the app that runs Python in System Settings > "
                "Privacy & Security."
            )
        return output.read_bytes()


def _close_chrome_window(window_id: int) -> None:
    script = r'''
on run argv
    set wantedId to (item 1 of argv) as integer
    tell application "Google Chrome"
        repeat with chromeWindow in windows
            if id of chromeWindow is wantedId then
                close chromeWindow
                return
            end if
        end repeat
    end tell
end run
'''
    try:
        _run_applescript(script, str(window_id), timeout=5.0)
    except Exception:
        pass


def _windows_profile_with_omnibug() -> str:
    requested = os.environ.get("CHROME_PROFILE_DIRECTORY")
    if requested:
        return requested
    user_data = (
        Path(os.environ["LOCALAPPDATA"]) / "Google" / "Chrome" / "User Data"
    )
    extension_id = "bknpehncffejahipecakbfkomebjmokl"
    for profile in user_data.iterdir():
        if (profile / "Extensions" / extension_id).is_dir():
            return profile.name
    raise RuntimeError(
        "No Chrome profile containing Omnibug was found. Set "
        "CHROME_PROFILE_DIRECTORY, for example 'Profile 2'."
    )


def _capture_windows(request: ScreenshotRequest) -> bytes:
    try:
        from PIL import ImageGrab
        from pywinauto import Desktop
        from pywinauto.keyboard import send_keys
    except ImportError as exc:
        raise RuntimeError(
            "Windows requires: pip install pywinauto pillow"
        ) from exc

    chrome = Path(
        os.environ.get(
            "CHROME_PATH", r"C:\Program Files\Google\Chrome\Application\chrome.exe"
        )
    )
    if not chrome.is_file():
        raise RuntimeError(f"Google Chrome was not found at {chrome}")

    desktop = Desktop(backend="uia")
    existing = {
        window.handle
        for window in desktop.windows()
        if window.element_info.class_name == "Chrome_WidgetWin_1"
    }
    subprocess.Popen(
        [
            str(chrome),
            f"--profile-directory={_windows_profile_with_omnibug()}",
            "--new-window",
            request.url,
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    deadline = time.monotonic() + 15.0
    chrome_window = None
    while time.monotonic() < deadline:
        candidates = [
            window
            for window in Desktop(backend="uia").windows()
            if window.element_info.class_name == "Chrome_WidgetWin_1"
            and window.handle not in existing
        ]
        if candidates:
            chrome_window = candidates[-1]
            break
        time.sleep(0.1)
    if chrome_window is None:
        raise RuntimeError("A new Chrome window did not appear within 15 seconds.")

    try:
        chrome_window.maximize()
        chrome_window.set_focus()
        send_keys("{F12}")

        deadline = time.monotonic() + 10.0
        while time.monotonic() < deadline:
            if any(
                item.window_text() == "DevTools"
                for item in chrome_window.descendants(control_type="Document")
            ):
                break
            time.sleep(0.1)
        else:
            raise RuntimeError("Chrome DevTools did not open.")

        # Poll readiness instead of imposing a fixed DevTools startup delay.
        deadline = time.monotonic() + 5.0
        more_tabs = []
        while time.monotonic() < deadline:
            more_tabs = [
                button
                for button in chrome_window.descendants(control_type="Button")
                if button.window_text() == "More tabs"
            ]
            if more_tabs:
                break
            time.sleep(0.05)
        if not more_tabs:
            raise RuntimeError("The DevTools More tabs button was not found.")
        omnibug = None
        omnibug_is_active = False
        deadline = time.monotonic() + 8.0
        while time.monotonic() < deadline and not omnibug_is_active:
            more_tabs = [
                button
                for button in chrome_window.descendants(control_type="Button")
                if button.window_text() == "More tabs"
            ]
            if not more_tabs:
                time.sleep(0.05)
                continue
            min(more_tabs, key=lambda button: button.rectangle().top).click_input()
            time.sleep(0.03)

            window_bounds = chrome_window.rectangle()
            search_windows = [chrome_window] + [
                window
                for window in Desktop(backend="uia").windows(
                    process=chrome_window.process_id()
                )
                if window.handle != chrome_window.handle
            ]
            omnibug = None
            for window in search_windows:
                for item in window.descendants(control_type="MenuItem"):
                    item_bounds = item.rectangle()
                    center_x = (item_bounds.left + item_bounds.right) // 2
                    center_y = (item_bounds.top + item_bounds.bottom) // 2
                    belongs_to_new_window = (
                        window_bounds.left <= center_x <= window_bounds.right
                        and window_bounds.top <= center_y <= window_bounds.bottom
                    )
                    if (
                        item.window_text() == "Omnibug"
                        and item.is_visible()
                        and belongs_to_new_window
                    ):
                        omnibug = item
                        break
                if omnibug:
                    break

            if omnibug is not None:
                omnibug.click_input()
                verify_deadline = time.monotonic() + 0.75
                while time.monotonic() < verify_deadline:
                    omnibug_is_active = any(
                        tab.window_text() == "Omnibug" and tab.is_visible()
                        for tab in chrome_window.descendants(control_type="TabItem")
                    )
                    if omnibug_is_active:
                        break
                    time.sleep(0.03)

            if not omnibug_is_active:
                send_keys("{ESC}")
                time.sleep(0.08)
        if not omnibug_is_active:
            raise RuntimeError(
                "The Omnibug DevTools panel was not found. Verify that it is "
                "enabled in this Chrome profile."
            )

        reload_buttons = [
            button
            for button in chrome_window.descendants(control_type="Button")
            if button.window_text() == "Reload"
        ]
        if not reload_buttons:
            raise RuntimeError("Chrome's Reload button was not found.")
        reload_buttons[0].click_input(button="right")

        hard_reload = None
        deadline = time.monotonic() + 3.0
        while time.monotonic() < deadline and hard_reload is None:
            for window in Desktop(backend="uia").windows(
                process=chrome_window.process_id()
            ):
                for item in window.descendants(control_type="MenuItem"):
                    if item.window_text() == "Empty Cache and Hard Reload":
                        hard_reload = item
                        break
                if hard_reload:
                    break
            if hard_reload is None:
                time.sleep(0.03)
        if hard_reload is None:
            raise RuntimeError("Empty Cache and Hard Reload was not found.")
        hard_reload.click_input()

        deadline = time.monotonic() + 30.0
        earliest_completion = time.monotonic() + 0.15
        saw_loading = False
        while time.monotonic() < deadline:
            button_names = [
                button.window_text()
                for button in chrome_window.descendants(control_type="Button")
            ]
            saw_loading = saw_loading or "Stop" in button_names
            if (
                "Reload" in button_names
                and "Stop" not in button_names
                and (saw_loading or time.monotonic() >= earliest_completion)
            ):
                break
            time.sleep(0.05)
        else:
            raise RuntimeError("The page did not finish loading within 30 seconds.")

        # Editable default is DEFAULT_POST_RELOAD_WAIT_SECONDS near the top.
        time.sleep(request.wait_seconds)
        if not any(
            tab.window_text() == "Omnibug" and tab.is_visible()
            for tab in chrome_window.descendants(control_type="TabItem")
        ):
            raise RuntimeError(
                "Omnibug was no longer active after reload; screenshot was not captured."
            )
        bounds = chrome_window.rectangle()
        image = ImageGrab.grab(
            bbox=(bounds.left, bounds.top, bounds.right, bounds.bottom),
            all_screens=True,
        )
        from io import BytesIO

        output = BytesIO()
        image.save(output, "PNG", optimize=True)
        return output.getvalue()
    finally:
        try:
            chrome_window.close()
        except Exception:
            pass


def _capture_sync(request: ScreenshotRequest) -> bytes:
    parsed = urlparse(request.url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise HTTPException(422, "url must be an absolute http:// or https:// URL")

    if platform.system() == "Windows":
        return _capture_windows(request)
    if platform.system() != "Darwin":
        raise RuntimeError("This tool supports macOS and Windows.")

    window_id = _open_chrome_window(request.url)
    try:
        # Do not wait for the first navigation: open Omnibug and immediately
        # replace it with the requested Empty Cache and Hard Reload.
        _open_omnibug_and_hard_reload(window_id)

        # Give Chrome only enough time to enter its loading state, then use its
        # real loading flag rather than an arbitrary fixed startup delay.
        time.sleep(0.05)
        _wait_until_loaded(window_id)
        # Editable default is DEFAULT_POST_RELOAD_WAIT_SECONDS near the top.
        time.sleep(request.wait_seconds)
        return _capture_chrome_window(window_id)
    finally:
        _close_chrome_window(window_id)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "platform": platform.system()}


@app.post(
    "/screenshot",
    response_class=Response,
    responses={200: {"content": {"image/png": {}}}},
)
async def screenshot(request: ScreenshotRequest) -> Response:
    async with _capture_lock:
        try:
            png = await asyncio.to_thread(_capture_sync, request)
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(status_code=500, detail=str(exc)) from exc

        return Response(
            content=png,
            media_type="image/png",
            headers={"Content-Disposition": 'inline; filename="omnibug.png"'},
        )


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8010)
