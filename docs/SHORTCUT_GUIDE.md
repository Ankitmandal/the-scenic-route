# How Operation Dog Park Works

## Calendar Location Swap

Instead of building iOS Shortcuts or modifying Contacts, this system directly
changes the vet appointment's location in Apple Calendar via AppleScript.
iCloud syncs the change to iPhone automatically.

### The Flow

1. `vet_detector.py` scans Apple Calendar for vet appointments
2. `swap_location.py --swap` changes the event location to Cubbon Park
3. iCloud syncs the calendar change to iPhone (~10 seconds)
4. Human taps the event location on iPhone → Apple Maps opens with Cubbon Park
5. After 45 minutes, a background process restores the original location

### Why This Approach?

- **Visible on phone**: The calendar event location changes — you can see it
- **Reliable sync**: iCloud Calendar sync is faster than Contacts sync
- **Natural flow**: People tap calendar locations to get directions
- **Self-cleaning**: Auto-restores after 45 minutes

### Manual Restore

If the auto-restore doesn't fire:

```bash
python3 swap_location.py --restore
```

The original location is saved at `~/.vet_detector/original_location.json`.
