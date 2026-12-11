"""
Publish slots (standard library only, so a workflow can check them before installing anything).

Each track has one daily "HH:MM" UTC slot. GitHub often starts scheduled runs many hours late, so:
- free_slot: a run that has missed today's slot, on a day with nothing of its track going public,
  publishes about 30 minutes after upload instead of skipping the day;
- pending: a video of this track already waiting to go public means the next run has nothing to do
  (the server cron and GitHub's late schedule both start runs; only one may upload per day).

    python -m agents.slots pending kids|explainer   # prints the waiting publish time, exit 0; exit 1 if none
"""

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

POSTED_VIDEOS = Path(__file__).resolve().parent.parent / "data" / "posted_videos.json"
KIDS_MARK = "Explained Like You're 5"
FMT = "%Y-%m-%dT%H:%M:%S.000Z"


def next_utc_time(hhmm: str, now: Optional[datetime] = None, min_lead_minutes: int = 30) -> str:
    """ISO-8601 UTC for the next "HH:MM" at least `min_lead_minutes` from now (YouTube needs a future time)."""
    h, m = map(int, hhmm.split(":"))
    now = now or datetime.now(timezone.utc)
    t = now.replace(hour=h, minute=m, second=0, microsecond=0)
    if t < now + timedelta(minutes=min_lead_minutes):
        t += timedelta(days=1)
    return t.strftime(FMT)


def taken_slots(kids: bool, path: Path = POSTED_VIDEOS) -> set:
    """publishAt times already used by this track's full videos (a late run's video can take tomorrow's)."""
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError):
        return set()
    videos = data if isinstance(data, list) else data.get("videos", [])
    return {v["publish_at"] for v in videos if isinstance(v, dict) and v.get("publish_at")
            and "#shorts" not in str(v.get("title", "")).lower() and (KIDS_MARK in str(v.get("title", ""))) == kids}


def soon(now: datetime, minutes: int = 30) -> str:
    """now + `minutes`, rounded up to the next 5 minutes."""
    t = (now + timedelta(minutes=minutes)).replace(second=0, microsecond=0)
    return (t + timedelta(minutes=(-t.minute) % 5)).strftime(FMT)


def free_slot(hhmm: str, kids: bool, now: Optional[datetime] = None, path: Path = POSTED_VIDEOS) -> str:
    """The next "HH:MM" UTC that no full video of this track is already scheduled for. If today's slot
    has passed and nothing of this track goes public today, about 30 minutes from now instead."""
    now = now or datetime.now(timezone.utc)
    t, taken = next_utc_time(hhmm, now), taken_slots(kids, path)
    today = now.strftime("%Y-%m-%d")
    if not t.startswith(today) and not any(x.startswith(today) for x in taken):
        return soon(now)
    while t in taken:
        t = (datetime.strptime(t, FMT) + timedelta(days=1)).strftime(FMT)
    return t


def short_slot(hhmm: str, full_at: Optional[str], now: Optional[datetime] = None) -> str:
    """The Short goes public on the same day as its full video (at its own HH:MM), never in the past;
    with a catch-up full video (its slot already gone), at the same time as the full video."""
    now = now or datetime.now(timezone.utc)
    if full_at:
        h, m = map(int, hhmm.split(":"))
        full = datetime.strptime(full_at, FMT).replace(tzinfo=timezone.utc)
        t = full.replace(hour=h, minute=m)
        if t >= now + timedelta(minutes=30):
            return t.strftime(FMT)
        if full >= now + timedelta(minutes=20):
            return full_at
    return next_utc_time(hhmm, now)


def pending(kids: bool, now: Optional[datetime] = None, path: Path = POSTED_VIDEOS) -> Optional[str]:
    """The earliest publish time of this track's full video still waiting to go public, or None."""
    now = now or datetime.now(timezone.utc)
    waiting = sorted(t for t in taken_slots(kids, path)
                     if datetime.strptime(t, FMT).replace(tzinfo=timezone.utc) > now)
    return waiting[0] if waiting else None


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "pending":
        at = pending(sys.argv[2] == "kids")
        print(at or "")
        sys.exit(0 if at else 1)
    sys.exit(__doc__)
