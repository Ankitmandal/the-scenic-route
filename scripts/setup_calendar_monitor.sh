#!/usr/bin/env bash
set -euo pipefail

# setup_calendar_monitor.sh
# --------------------------
# Dual-mode script:
#   No args  → sets up a daily cron job to run vet_detector.py at midnight
#   --run    → executes the check (called by cron) and sends notifications

SCRIPT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
VET_DIR="$HOME/.vet_detector"
LOG_FILE="$VET_DIR/log.txt"
PYTHON="python3"
DETECTOR="$SCRIPT_DIR/vet_detector.py"

# ---------------------------------------------------------------------------
# Notification helper
# ---------------------------------------------------------------------------

send_notification() {
    local title="$1"
    local message="$2"

    if command -v osascript &>/dev/null; then
        osascript -e "display notification \"$message\" with title \"$title\" sound name \"Submarine\""
    elif command -v notify-send &>/dev/null; then
        notify-send "$title" "$message"
    else
        echo "[$title] $message" >&2
    fi
}

# ---------------------------------------------------------------------------
# Cron execution mode (--run)
# ---------------------------------------------------------------------------

if [ "${1:-}" = "--run" ]; then
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] Running vet detector check..."

    set +e
    RESULT=$("$PYTHON" "$DETECTOR" --check-tomorrow 2>&1)
    EXIT_CODE=$?
    set -e

    if [ $EXIT_CODE -eq 0 ]; then
        # Vet appointment found for tomorrow
        echo "[$(date '+%Y-%m-%d %H:%M:%S')] Vet appointment detected for tomorrow"
        echo "$RESULT"
        send_notification \
            "The Scenic Route" \
            "System ready for tomorrow — detour is armed 🐕"
    elif [ $EXIT_CODE -eq 2 ]; then
        echo "[$(date '+%Y-%m-%d %H:%M:%S')] No vet appointments for tomorrow. All clear."
    else
        echo "[$(date '+%Y-%m-%d %H:%M:%S')] ERROR running vet detector:"
        echo "$RESULT"
        send_notification \
            "The Scenic Route" \
            "Error checking calendar. See log: $LOG_FILE"
    fi

    exit 0
fi

# ---------------------------------------------------------------------------
# Setup mode (default, no args)
# ---------------------------------------------------------------------------

echo "=== The Scenic Route — Cron Setup ==="
echo ""

# [1/4] Check prerequisites
echo "[1/4] Checking prerequisites..."

if ! command -v "$PYTHON" &>/dev/null; then
    echo "  ERROR: python3 not found. Install Python 3.11+ first."
    exit 1
fi
echo "  python3: $(command -v "$PYTHON")"

if [ ! -f "$DETECTOR" ]; then
    echo "  ERROR: vet_detector.py not found at $DETECTOR"
    exit 1
fi
echo "  vet_detector.py: $DETECTOR"

if ! "$PYTHON" -c "import EventKit" 2>/dev/null; then
    echo "  WARNING: pyobjc-framework-EventKit not installed."
    echo "  Run: pip install -r $SCRIPT_DIR/requirements.txt"
fi

# [2/4] Create state directory
echo "[2/4] Setting up $VET_DIR..."
mkdir -p "$VET_DIR"
chmod 700 "$VET_DIR"
touch "$LOG_FILE"
echo "  Log file: $LOG_FILE"

# [3/4] Register cron job
echo "[3/4] Registering cron job..."

CRON_CMD="0 0 * * * $SCRIPT_DIR/scripts/setup_calendar_monitor.sh --run >> $LOG_FILE 2>&1"

if crontab -l 2>/dev/null | grep -q "the-scenic-route\|vet_detector"; then
    echo "  Cron job already exists. Skipping."
    echo "  To update: run 'crontab -e' and modify the the-scenic-route line."
else
    (crontab -l 2>/dev/null; echo "$CRON_CMD") | crontab -
    echo "  Registered: daily at midnight"
    echo "  $CRON_CMD"
fi

# [4/4] Verify
echo "[4/4] Verifying..."

if crontab -l 2>/dev/null | grep -q "the-scenic-route"; then
    echo "  Cron job is active."
else
    echo "  WARNING: Could not verify cron job registration."
fi

echo ""
echo "=== Done ==="
echo ""
echo "Logs:     $LOG_FILE"
echo "Test run: $0 --run"
echo ""
echo "The cron job will run vet_detector.py at midnight every day."
echo "If a vet appointment is found for the next day, you'll get a macOS notification."
