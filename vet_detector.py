#!/usr/bin/env python3
"""
vet_detector.py — Scans Apple Calendar for upcoming vet appointments.

Uses macOS EventKit via PyObjC to read calendar events directly.
No OAuth, no cloud console — just a one-time macOS permission prompt.

When a vet visit is detected, prints event details and reminds the user
to set up the iOS Shortcut that reroutes CarPlay navigation to a dog park.

Exit codes:
    0 — vet appointment(s) found
    1 — error (permissions, EventKit)
    2 — no vet appointments found
"""

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone

import EventKit
from Foundation import NSDate

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

VET_KEYWORDS = ["vet", "clinic", "vaccination", "checkup", "veterinary", "pet doctor"]

PARK_ADDRESS = "Cubbon Park, Kasturba Road, Bangalore, Karnataka 560001"

# ---------------------------------------------------------------------------
# Apple Calendar (EventKit) helpers
# ---------------------------------------------------------------------------


def get_event_store():
    """Create an EventKit event store and request calendar access."""
    store = EventKit.EKEventStore.alloc().init()

    # Request access synchronously using a semaphore
    import threading
    granted = [False]
    error = [None]
    sem = threading.Semaphore(0)

    def handler(granted_val, err):
        granted[0] = granted_val
        error[0] = err
        sem.release()

    store.requestAccessToEntityType_completion_(
        EventKit.EKEntityTypeEvent, handler
    )
    sem.acquire()

    if not granted[0]:
        err_msg = str(error[0]) if error[0] else "Unknown"
        print(
            "ERROR: Calendar access denied.\n"
            "\n"
            "Grant access in:\n"
            "  System Settings → Privacy & Security → Calendars\n"
            "  Enable access for Terminal (or your terminal app)\n"
            f"\n  Error: {err_msg}"
        )
        sys.exit(1)

    return store


def get_upcoming_events(store, days=7):
    """Fetch events from all calendars for the next N days."""
    now = NSDate.date()
    end = NSDate.dateWithTimeIntervalSinceNow_(days * 86400)

    calendars = store.calendarsForEntityType_(EventKit.EKEntityTypeEvent)
    predicate = store.predicateForEventsWithStartDate_endDate_calendars_(
        now, end, calendars
    )
    events = store.eventsMatchingPredicate_(predicate)
    return list(events) if events else []


# ---------------------------------------------------------------------------
# Event filtering
# ---------------------------------------------------------------------------


def is_vet_event(event):
    """Return True if the event title or notes contain a vet keyword."""
    title = (event.title() or "").lower()
    notes = (event.notes() or "").lower()
    text = f"{title} {notes}"
    return any(keyword in text for keyword in VET_KEYWORDS)


def filter_tomorrow(events):
    """Keep only events whose start date is tomorrow."""
    tomorrow = (datetime.now(timezone.utc) + timedelta(days=1)).date()
    filtered = []
    for event in events:
        start_date = nsdate_to_datetime(event.startDate()).date()
        if start_date == tomorrow:
            filtered.append(event)
    return filtered


# ---------------------------------------------------------------------------
# Date conversion
# ---------------------------------------------------------------------------


def nsdate_to_datetime(nsdate):
    """Convert an NSDate to a Python datetime."""
    timestamp = nsdate.timeIntervalSince1970()
    return datetime.fromtimestamp(timestamp, tz=timezone.utc)


# ---------------------------------------------------------------------------
# Output formatting
# ---------------------------------------------------------------------------


def format_event(event):
    """Return a human-readable string for a calendar event."""
    title = event.title() or "(No title)"
    location = event.location() or "Not specified"
    start = nsdate_to_datetime(event.startDate()).strftime("%Y-%m-%d %H:%M")
    end = nsdate_to_datetime(event.endDate()).strftime("%Y-%m-%d %H:%M")
    calendar_name = event.calendar().title() if event.calendar() else "Unknown"

    return (
        f"  Title:    {title}\n"
        f"  Start:    {start}\n"
        f"  End:      {end}\n"
        f"  Location: {location}\n"
        f"  Calendar: {calendar_name}"
    )


def event_to_dict(event):
    """Convert an EKEvent to a simple dict for JSON output."""
    return {
        "title": event.title() or "(No title)",
        "start": nsdate_to_datetime(event.startDate()).isoformat(),
        "end": nsdate_to_datetime(event.endDate()).isoformat(),
        "location": event.location() or None,
        "calendar": event.calendar().title() if event.calendar() else None,
    }


def print_shortcut_reminder(vet_events):
    """Print a reminder about the iOS Shortcut with detected event info."""
    print("\n" + "=" * 60)
    print("VET APPOINTMENT DETECTED — DETOUR SYSTEM ACTIVE")
    print("=" * 60)
    print(f"\nTarget destination: {PARK_ADDRESS}")
    print(f"Events found: {len(vet_events)}")
    print("\nEnsure the iOS Shortcut is configured on your iPhone.")
    print("See: docs/SHORTCUT_GUIDE.md for setup instructions.")
    print(
        "\nThe Shortcut will trigger automatically when CarPlay connects"
        "\nafter a vet visit and reroute navigation to the park."
    )
    print("=" * 60)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def main():
    parser = argparse.ArgumentParser(
        description="Scan Apple Calendar for upcoming vet appointments."
    )
    parser.add_argument(
        "--days",
        type=int,
        default=7,
        help="Number of days to look ahead (default: 7)",
    )
    parser.add_argument(
        "--check-tomorrow",
        action="store_true",
        help="Only check for vet appointments tomorrow (used by cron)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output results as JSON",
    )
    args = parser.parse_args()

    # Connect to Apple Calendar
    try:
        store = get_event_store()
    except Exception as e:
        print(f"ERROR: Failed to access Apple Calendar: {e}")
        sys.exit(1)

    # Fetch events
    try:
        events = get_upcoming_events(store, days=args.days)
    except Exception as e:
        print(f"ERROR: Failed to fetch calendar events: {e}")
        sys.exit(1)

    # Filter for vet events
    vet_events = [e for e in events if is_vet_event(e)]

    if args.check_tomorrow:
        vet_events = filter_tomorrow(vet_events)

    # Output
    if not vet_events:
        if args.json:
            print(json.dumps({"found": False, "events": []}, indent=2))
        else:
            scope = "tomorrow" if args.check_tomorrow else f"the next {args.days} days"
            print(f"No vet appointments found for {scope}.")
        sys.exit(2)

    if args.json:
        output = {
            "found": True,
            "count": len(vet_events),
            "park_address": PARK_ADDRESS,
            "events": [event_to_dict(e) for e in vet_events],
        }
        print(json.dumps(output, indent=2))
    else:
        scope = "tomorrow" if args.check_tomorrow else f"the next {args.days} days"
        print(f"Found {len(vet_events)} vet appointment(s) for {scope}:\n")
        for i, event in enumerate(vet_events, 1):
            print(f"[{i}]")
            print(format_event(event))
            print()
        print_shortcut_reminder(vet_events)

    sys.exit(0)


if __name__ == "__main__":
    main()
