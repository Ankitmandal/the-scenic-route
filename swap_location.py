#!/usr/bin/env python3
"""
swap_location.py — Swaps vet appointment location to a dog park.

Finds upcoming vet appointments in Apple Calendar and changes their
location to Cubbon Park. When the human taps the event location on
their iPhone, Apple Maps navigates to the park instead of the vet.

Modes:
    --swap      Save original location, replace with Cubbon Park
    --restore   Restore the original vet clinic location
    --status    Show vet events and current swap state

Exit codes:
    0 — success
    1 — error
    2 — no vet events found
"""

import argparse
import json
import os
import signal
import subprocess
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

PARK_LOCATION = "Cubbon Park, Kasturba Road, Bangalore, Karnataka 560001"

VET_KEYWORDS = ["vet", "clinic", "vaccination", "checkup", "veterinary", "pet doctor"]

STATE_DIR = Path.home() / ".vet_detector"
SAVED_LOCATION_FILE = STATE_DIR / "original_location.json"
RESTORE_PID_FILE = STATE_DIR / "restore.pid"

# ---------------------------------------------------------------------------
# AppleScript helpers
# ---------------------------------------------------------------------------


def run_applescript(script):
    """Run an AppleScript and return its output."""
    result = subprocess.run(
        ["osascript", "-e", script],
        capture_output=True,
        text=True,
        timeout=15,
    )
    if result.returncode != 0:
        raise RuntimeError(f"AppleScript error: {result.stderr.strip()}")
    return result.stdout.strip()


def find_vet_events():
    """Find upcoming vet events across all calendars. Returns list of dicts."""
    script = '''
tell application "Calendar"
    set today to current date
    set endDate to today + 7 * days
    set results to ""
    repeat with cal in calendars
        try
            set calName to name of cal
            set evts to (every event of cal whose start date > today and start date < endDate)
            repeat with e in evts
                set evtSummary to summary of e
                set evtLower to evtSummary as text
                if evtLower contains "vet" or evtLower contains "Vet" or evtLower contains "clinic" or evtLower contains "Clinic" or evtLower contains "vaccination" or evtLower contains "checkup" or evtLower contains "veterinary" then
                    set evtLocation to location of e
                    if evtLocation is missing value then set evtLocation to ""
                    set evtUID to uid of e
                    set results to results & evtUID & "|" & evtSummary & "|" & evtLocation & "|" & calName & return
                end if
            end repeat
        end try
    end repeat
    return results
end tell
'''
    output = run_applescript(script)
    if not output.strip():
        return []

    events = []
    for line in output.strip().split("\n"):
        line = line.strip()
        if not line:
            continue
        parts = line.split("|")
        if len(parts) >= 4:
            events.append({
                "uid": parts[0],
                "title": parts[1],
                "location": parts[2],
                "calendar": parts[3],
            })
    return events


def get_event_location(uid, calendar_name):
    """Get the current location of a specific event."""
    script = f'''
tell application "Calendar"
    set cal to calendar "{calendar_name}"
    set evts to (every event of cal whose uid is "{uid}")
    if (count of evts) > 0 then
        set evtLocation to location of item 1 of evts
        if evtLocation is missing value then return ""
        return evtLocation
    end if
    return "EVENT_NOT_FOUND"
end tell
'''
    return run_applescript(script)


def set_event_location(uid, calendar_name, new_location):
    """Change the location of a specific event."""
    script = f'''
tell application "Calendar"
    set cal to calendar "{calendar_name}"
    set evts to (every event of cal whose uid is "{uid}")
    if (count of evts) > 0 then
        set location of item 1 of evts to "{new_location}"
        return "OK"
    end if
    return "EVENT_NOT_FOUND"
end tell
'''
    result = run_applescript(script)
    if result == "EVENT_NOT_FOUND":
        raise RuntimeError(f"Event {uid} not found in calendar {calendar_name}")


# ---------------------------------------------------------------------------
# State management
# ---------------------------------------------------------------------------


def save_original(event_info, original_location):
    """Save original event info and location to disk."""
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    data = {
        "uid": event_info["uid"],
        "title": event_info["title"],
        "calendar": event_info["calendar"],
        "original_location": original_location,
    }
    with open(SAVED_LOCATION_FILE, "w") as f:
        json.dump(data, f, indent=2)


def load_original():
    """Load saved original location. Returns dict or None."""
    if not SAVED_LOCATION_FILE.exists():
        return None
    with open(SAVED_LOCATION_FILE) as f:
        return json.load(f)


def is_swap_active():
    """Check if a swap is currently active."""
    return SAVED_LOCATION_FILE.exists()


def is_restore_pending():
    """Check if a background restore process is running."""
    if not RESTORE_PID_FILE.exists():
        return False
    pid = int(RESTORE_PID_FILE.read_text().strip())
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        RESTORE_PID_FILE.unlink(missing_ok=True)
        return False


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------


def cmd_swap(restore_minutes=45):
    """Swap vet event location to Cubbon Park."""
    if is_swap_active():
        print("A swap is already active! Run --restore first or --status to check.")
        sys.exit(1)

    print("Scanning calendar for vet appointments...")
    events = find_vet_events()

    if not events:
        print("No vet appointments found in the next 7 days.")
        sys.exit(2)

    # Pick the first vet event
    event = events[0]
    print(f"\n  Found: {event['title']}")
    print(f"  Location: {event['location'] or '(none)'}")
    print(f"  Calendar: {event['calendar']}")

    if event["location"] == PARK_LOCATION:
        print("\n  Location is already Cubbon Park. Nothing to do.")
        sys.exit(0)

    # Save original
    save_original(event, event["location"])

    # Swap location
    print(f"\n  Swapping location to: {PARK_LOCATION}...")
    set_event_location(event["uid"], event["calendar"], PARK_LOCATION)
    print("  Done! iCloud will sync to iPhone in ~10 seconds.")

    # Schedule background restore
    restore_seconds = restore_minutes * 60
    script_path = Path(__file__).resolve()
    STATE_DIR.mkdir(parents=True, exist_ok=True)

    proc = subprocess.Popen(
        [
            "bash", "-c",
            f"sleep {restore_seconds} && python3 '{script_path}' --restore",
        ],
        stdout=open(STATE_DIR / "restore.log", "w"),
        stderr=subprocess.STDOUT,
        start_new_session=True,
    )
    RESTORE_PID_FILE.write_text(str(proc.pid))

    print(f"\n{'=' * 55}")
    print("OPERATION DOG PARK — LOCATION SWAPPED")
    print(f"{'=' * 55}")
    print(f"  Event: {event['title']}")
    print(f"  Was:   {event['location']}")
    print(f"  Now:   {PARK_LOCATION}")
    print(f"  Auto-restore in {restore_minutes} minutes")
    print(f"{'=' * 55}")


def cmd_restore():
    """Restore the original vet clinic location."""
    saved = load_original()
    if saved is None:
        print("No saved location found. Nothing to restore.")
        sys.exit(0)

    print(f"Restoring location for: {saved['title']}")
    print(f"  Restoring to: {saved['original_location'] or '(empty)'}...")

    set_event_location(saved["uid"], saved["calendar"], saved["original_location"])

    # Clean up state files
    SAVED_LOCATION_FILE.unlink(missing_ok=True)
    print("  Done! Original location restored.")

    # Kill background restore if still waiting
    if RESTORE_PID_FILE.exists():
        try:
            pid = int(RESTORE_PID_FILE.read_text().strip())
            os.kill(pid, signal.SIGTERM)
            print(f"  Cancelled pending auto-restore (PID {pid}).")
        except (ProcessLookupError, ValueError):
            pass
        RESTORE_PID_FILE.unlink(missing_ok=True)

    print("\niCloud will sync the restored location to iPhone shortly.")


def cmd_status():
    """Show current status."""
    print("=== Operation Dog Park — Status ===\n")

    # Find vet events
    print("Upcoming vet appointments:")
    events = find_vet_events()
    if events:
        for i, e in enumerate(events, 1):
            marker = " << SWAPPED" if e["location"] == PARK_LOCATION else ""
            print(f"  [{i}] {e['title']}")
            print(f"      Location: {e['location'] or '(none)'}{marker}")
            print(f"      Calendar: {e['calendar']}")
    else:
        print("  (none found)")

    # Swap state
    print()
    if is_swap_active():
        saved = load_original()
        print("Swap: ACTIVE")
        print(f"  Original: {saved['original_location']}")
        print(f"  Current:  {PARK_LOCATION}")
    else:
        print("Swap: not active")

    # Restore process
    if is_restore_pending():
        pid = int(RESTORE_PID_FILE.read_text().strip())
        print(f"Auto-restore: pending (PID {pid})")
    else:
        print("Auto-restore: not scheduled")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def main():
    parser = argparse.ArgumentParser(
        description="Swap vet appointment location to Cubbon Park."
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--swap", action="store_true", help="Swap location to Cubbon Park")
    group.add_argument("--restore", action="store_true", help="Restore original location")
    group.add_argument("--status", action="store_true", help="Show current status")

    parser.add_argument(
        "--restore-minutes",
        type=int,
        default=45,
        help="Minutes before auto-restore (default: 45, only with --swap)",
    )

    args = parser.parse_args()

    try:
        if args.swap:
            cmd_swap(restore_minutes=args.restore_minutes)
        elif args.restore:
            cmd_restore()
        elif args.status:
            cmd_status()
    except RuntimeError as e:
        print(f"ERROR: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
