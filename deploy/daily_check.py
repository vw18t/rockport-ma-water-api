"""Ask the app for a fresh reading once a day, so each week gets saved.

Runs in its own container next to the app. A failed or stale reading is retried
sooner and written to the log.
"""

import json
import time
import urllib.request

URL = "http://app:8080/api/water-system/capacity?force_refresh=true"
DAY_SECONDS = 24 * 60 * 60
RETRY_SECONDS = 60 * 60


def check(url: str = URL) -> bool:
    """Request a fresh reading, log the outcome and return True if it was current."""
    try:
        with urllib.request.urlopen(url, timeout=60) as response:
            reading = json.load(response)
        if reading.get("stale"):
            print(f"Town page problem ({reading.get('stale_reason')}); the app is serving its last saved reading", flush=True)
            return False
        print(f"Fetched reading for {reading.get('current_volume_date_range')}", flush=True)
        return True
    except Exception as exc:
        print(f"Daily check failed: {exc}", flush=True)
        return False


def main() -> None:
    """Check forever: daily after a success, hourly after a failure."""
    while True:
        time.sleep(DAY_SECONDS if check() else RETRY_SECONDS)


if __name__ == "__main__":
    main()
