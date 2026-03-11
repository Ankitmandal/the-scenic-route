#!/usr/bin/env bash
set -euo pipefail

# test.sh — Diagnostic checks for The Scenic Route

SCRIPT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
PYTHON="python3"
PASS=0
FAIL=0
WARN=0

ok()   { echo "  OK:   $1"; PASS=$((PASS + 1)); }
fail() { echo "  FAIL: $1"; FAIL=$((FAIL + 1)); }
warn() { echo "  WARN: $1"; WARN=$((WARN + 1)); }

echo "=== Operation Dog Park — Diagnostics ==="
echo ""

# [1/6] Python
echo "[1/6] Python..."
if command -v "$PYTHON" &>/dev/null; then
    VERSION=$("$PYTHON" --version 2>&1)
    ok "$VERSION"
else
    fail "python3 not found"
fi

# [2/6] Dependencies
echo "[2/6] Python packages..."
for pkg in EventKit Foundation; do
    if "$PYTHON" -c "import $pkg" 2>/dev/null; then
        ok "$pkg"
    else
        fail "$pkg not installed (run: pip install -r requirements.txt)"
    fi
done

# [3/6] Calendar access
echo "[3/6] Calendar access..."
if [ "$(uname)" = "Darwin" ]; then
    ok "Running on macOS (EventKit available)"
else
    fail "Not running on macOS — EventKit requires macOS"
fi

# [4/6] Calendar app
echo "[4/6] Calendar app..."
if osascript -e 'tell application "Calendar" to get name of calendar 1' &>/dev/null; then
    ok "Calendar app accessible via AppleScript"
else
    warn "Calendar app not running — launch it before using swap_location.py"
fi

# [5/6] Cron job
echo "[5/6] Cron job..."
if crontab -l 2>/dev/null | grep -q "the-scenic-route\|vet_detector"; then
    ok "Cron job registered"
else
    warn "No cron job found (run: bash scripts/setup_calendar_monitor.sh)"
fi

# [6/6] Script syntax check
echo "[6/6] Script validation..."
if "$PYTHON" -c "import py_compile; py_compile.compile('$SCRIPT_DIR/vet_detector.py', doraise=True)" 2>/dev/null; then
    ok "vet_detector.py compiles without errors"
else
    fail "vet_detector.py has syntax errors"
fi

if "$PYTHON" -c "import py_compile; py_compile.compile('$SCRIPT_DIR/swap_location.py', doraise=True)" 2>/dev/null; then
    ok "swap_location.py compiles without errors"
else
    fail "swap_location.py has syntax errors"
fi

if bash -n "$SCRIPT_DIR/scripts/setup_calendar_monitor.sh" 2>/dev/null; then
    ok "setup_calendar_monitor.sh syntax OK"
else
    fail "setup_calendar_monitor.sh has syntax errors"
fi

# Summary
echo ""
echo "=== Results ==="
echo "  Passed:   $PASS"
echo "  Failed:   $FAIL"
echo "  Warnings: $WARN"

if [ $FAIL -gt 0 ]; then
    echo ""
    echo "Fix the failures above before using the system."
    exit 1
fi

echo ""
echo "All checks passed. System is ready."
exit 0
