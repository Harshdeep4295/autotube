"""
One JSON snapshot of the channel for the report page: YouTube Analytics totals, days, videos,
traffic sources and search terms, plus Instagram and Facebook counts. Read-only. Run by the
"Channel Report" workflow, which publishes the file as a release asset.

    python scripts/channel_report.py --days 90 --out report.json

Analytics data is usually two to three days behind; "data_through" says how far it reaches.
"""

import argparse
import json
import os
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from googleapiclient.discovery import build  # noqa: E402

from agents.upload_agent import UploadAgent  # noqa: E402
from scripts.social_stats import get  # noqa: E402
from scripts.post_reels import page_token_for  # noqa: E402


RETENTION_VIDEOS = 12   # long videos (most viewed first) that get a retention curve


def rows(ya, start: str, end: str, metrics: str, **kw) -> List[List]:
    try:
        return ya.reports().query(ids="channel==MINE", startDate=start, endDate=end, metrics=metrics, **kw).execute().get("rows", [])
    except Exception as e:  # noqa: BLE001 — one refused report must not lose the others
        print(f"(report {kw.get('dimensions', 'totals')} not available: {str(e)[-200:]})", file=sys.stderr)
        return []


def reach(creds, since: str) -> Dict[str, Dict]:
    """Thumbnail impressions and click rate per video, from the Reporting API's daily reach files (the
    only place YouTube gives them; scripts/channel_admin.py reach-job starts it). {} until files exist."""
    import csv
    import io
    from google.auth.transport.requests import AuthorizedSession
    yr = build("youtubereporting", "v1", credentials=creds)
    job = next((j for j in yr.jobs().list().execute().get("jobs", []) if j.get("reportTypeId") == "channel_reach_basic_a1"), None)
    if not job:
        return {}
    http, out, token = AuthorizedSession(creds), {}, None
    while True:
        res = yr.jobs().reports().list(jobId=job["id"], pageToken=token, startTimeAtOrAfter=f"{since}T00:00:00Z").execute()
        for rep in res.get("reports", []):
            for row in csv.DictReader(io.StringIO(http.get(rep["downloadUrl"], timeout=60).text)):
                imp = int(float(row.get("video_thumbnail_impressions") or 0))
                v = out.setdefault(row.get("video_id", ""), {"impressions": 0, "clicks": 0.0})
                v["impressions"] += imp
                v["clicks"] += imp * float(row.get("video_thumbnail_impressions_ctr") or 0)
        token = res.get("nextPageToken")
        if not token:
            break
    return out


def youtube(days: int) -> Dict:
    yt = UploadAgent().youtube
    ya = build("youtubeAnalytics", "v2", credentials=yt._http.credentials)
    end, start = date.today().isoformat(), (date.today() - timedelta(days=days)).isoformat()
    tot = (rows(ya, start, end, "views,estimatedMinutesWatched,subscribersGained,subscribersLost,likes,comments,shares") or [[0] * 7])[0]
    by_day = rows(ya, start, end, "views,estimatedMinutesWatched", dimensions="day", sort="day", maxResults=200)
    vids = rows(ya, start, end, "views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,subscribersGained,likes",
                dimensions="video", sort="-views", maxResults=200)
    try:
        ctr = reach(yt._http.credentials, start)
    except Exception as e:  # noqa: BLE001 — the rest of the report is still worth publishing
        print(f"(reach report not available: {str(e)[-200:]})", file=sys.stderr)
        ctr = {}
    titles = {}
    ids = [r[0] for r in vids]
    for i in range(0, len(ids), 50):
        for v in yt.videos().list(part="snippet", id=",".join(ids[i:i + 50])).execute().get("items", []):
            titles[v["id"]] = v["snippet"]["title"]
    pair = lambda dim, n=25, **kw: [  # noqa: E731
        {"name": str(r[0]), "views": r[1], "minutes": r[2], "pct": round(r[3], 1) if len(r) > 3 else None}
        for r in rows(ya, start, end, kw.pop("metrics", "views,estimatedMinutesWatched,averageViewPercentage"),
                      dimensions=dim, sort="-views", maxResults=n, **kw)]
    retention = {}
    for r in [r for r in vids if "#shorts" not in titles.get(r[0], "").lower()][:RETENTION_VIDEOS]:
        curve = rows(ya, start, end, "audienceWatchRatio", dimensions="elapsedVideoTimeRatio",
                     filters=f"video=={r[0]};audienceType==ORGANIC")
        if curve:   # share of viewers still watching at each point (1.0 = everyone who started)
            retention[r[0]] = [[round(x, 2), round(w, 3)] for x, w in curve[::5]]
    return {
        "start": start, "data_through": by_day[-1][0] if by_day else None,
        "totals": dict(zip(("views", "minutes", "subs_gained", "subs_lost", "likes", "comments", "shares"), tot)),
        "days": [{"day": d, "views": v, "minutes": m} for d, v, m in by_day],
        "videos": [{"id": r[0], "title": titles.get(r[0], r[0]), "short": "#shorts" in titles.get(r[0], "").lower(),
                    "views": r[1], "minutes": r[2], "avg_seconds": r[3], "pct": round(r[4], 1), "subs": r[5], "likes": r[6],
                    "impressions": ctr.get(r[0], {}).get("impressions"),
                    "ctr": click_rate(ctr.get(r[0]))}
                   for r in vids],
        "impressions": sum(v["impressions"] for v in ctr.values()),
        "ctr": click_rate({"impressions": sum(v["impressions"] for v in ctr.values()),
                           "clicks": sum(v["clicks"] for v in ctr.values())}),
        "retention": retention,
        "sources": pair("insightTrafficSourceType"),
        "types": pair("creatorContentType"),
        "search": pair("insightTrafficSourceDetail", metrics="views,estimatedMinutesWatched",
                       filters="insightTrafficSourceType==YT_SEARCH"),
    }


def click_rate(v) -> "float | None":
    """Share of impressions that became a view, in the unit the reach file uses."""
    return round(v["clicks"] / v["impressions"], 4) if v and v.get("impressions") else None


def social() -> Dict:
    out: Dict = {}
    token = os.getenv("META_ACCESS_TOKEN", "").strip()
    ig, page = os.getenv("INSTAGRAM_ACCOUNT_ID", "").strip(), os.getenv("FACEBOOK_PAGE_ID", "").strip()
    if token and ig:
        acct = get(ig, token, fields="username,followers_count,media_count") or {}
        media = (get(f"{ig}/media", token, limit=50, fields="like_count,comments_count") or {}).get("data", [])
        out["instagram"] = {"username": acct.get("username"), "followers": acct.get("followers_count"),
                            "posts": acct.get("media_count"), "likes": sum(m.get("like_count") or 0 for m in media),
                            "comments": sum(m.get("comments_count") or 0 for m in media)}
    if token and page:
        pt = page_token_for(page, token)
        p = get(page, pt, fields="name,followers_count,fan_count") or {}
        vids = (get(f"{page}/videos", pt, limit=50, fields="views") or {}).get("data", [])
        reels = (get(f"{page}/video_reels", pt, limit=50, fields="id") or {}).get("data", [])
        plays = 0
        for r in reels[:25]:   # Reel plays live in each Reel's insights, not in "views"
            for m in (get(f"{r['id']}/video_insights", pt, metric="blue_reels_play_count") or {}).get("data", []):
                plays += (m.get("values") or [{}])[0].get("value") or 0
        out["facebook"] = {"name": p.get("name"), "followers": p.get("followers_count"),
                           "posts": len(vids), "reels": len(reels), "reel_plays": plays,
                           "views": sum(v.get("views") or 0 for v in vids)}
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=90)
    ap.add_argument("--out", default="report.json")
    a = ap.parse_args()
    report = {"generated": datetime.now(timezone.utc).isoformat(timespec="minutes"), "youtube": youtube(a.days)}
    try:
        report.update(social())
    except Exception as e:  # noqa: BLE001 — the YouTube part is still worth publishing
        print(f"(social numbers not available: {str(e)[:200]})", file=sys.stderr)
    Path(a.out).write_text(json.dumps(report, indent=1))
    t = report["youtube"]["totals"]
    print(f"{a.out}: {t['views']} views, {t['minutes']} min, data through {report['youtube']['data_through']}")


if __name__ == "__main__":
    main()
