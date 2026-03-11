# Operation Dog Park

A dog's revenge system: swap the vet appointment's location to a dog park
so "Get Directions" on the calendar takes your human to Cubbon Park instead.

## How It Works

A Python script reads your macOS Apple Calendar for vet appointments. When one
is found, another script swaps the event's location to Cubbon Park via
AppleScript. iCloud syncs the change to iPhone. When the human taps the event
location for directions, Apple Maps navigates to the park. The original
location auto-restores after 45 minutes.

| Component                    | Role                                          |
|------------------------------|-----------------------------------------------|
| `vet_detector.py`           | Scans Apple Calendar for vet-related events   |
| `swap_location.py`          | Swaps event location via AppleScript + iCloud |
| `setup_calendar_monitor.sh` | Daily cron check + macOS notification         |

```
  vet_detector.py → finds "Vet checkup for Freckles"
       │              at "Happy Paws Clinic, Indiranagar"
       ▼
  swap_location.py --swap
       │
       ▼
  Calendar event location changed:
  "Happy Paws Clinic" → "Cubbon Park, Bangalore"
       │
       ▼
  iCloud sync (~10 sec) → iPhone calendar updates
       │
       ▼
  Human taps location → Apple Maps → Cubbon Park
       │
       ▼
  45 min later: swap_location.py --restore
  Location reverts to "Happy Paws Clinic"
```

## Prerequisites

- macOS (uses Apple Calendar via EventKit + AppleScript)
- Python 3.11+
- iCloud Calendar sync enabled (Mac and iPhone)
- Calendar app running on Mac

## Quick Start

```bash
cd the-scenic-route
pip install -r requirements.txt

# Scan calendar for vet appointments
python3 vet_detector.py

# Swap vet event location to Cubbon Park
python3 swap_location.py --swap

# Check status
python3 swap_location.py --status

# Restore original location
python3 swap_location.py --restore
```

## Usage

### Check for vet appointments
```bash
python3 vet_detector.py              # next 7 days
python3 vet_detector.py --days 14    # next 14 days
python3 vet_detector.py --json       # JSON output
```

### Manage the location swap
```bash
python3 swap_location.py --swap                      # swap to Cubbon Park
python3 swap_location.py --swap --restore-minutes 10  # custom restore time
python3 swap_location.py --status                    # check current state
python3 swap_location.py --restore                   # restore immediately
```

## Project Structure

```
the-scenic-route/
├── README.md
├── CLAUDE.md                     ← Claude Code persona + demo instructions
├── .gitignore
├── requirements.txt
├── vet_detector.py               ← calendar scanning via EventKit
├── swap_location.py              ← event location swap via AppleScript
├── config/
│   └── .env.example
├── scripts/
│   ├── setup_calendar_monitor.sh ← cron job setup
│   └── test.sh                   ← diagnostics
└── docs/
    └── SHORTCUT_GUIDE.md         ← how the calendar approach works
```

## License

MIT
