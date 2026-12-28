"""
Small channel housekeeping tasks, run through the "Channel Admin" workflow (it has the
YouTube token; nothing else does).

    python scripts/channel_admin.py status
    python scripts/channel_admin.py playlist-add --video TdWMrNFhfig --playlist "Explained Like You're 5"
    python scripts/channel_admin.py home-section --playlist "Explained Like You're 5"
    python scripts/channel_admin.py home-first --playlist "Run AI Locally"
    python scripts/channel_admin.py playlist-fill --playlist "Run AI Locally" --track explainer
    python scripts/channel_admin.py topic-fill [--dry-run]
    python scripts/channel_admin.py home-remove --playlist "Explained Like You're 5"

`topic-fill` puts every public explainer into each topic playlist (config.TOPIC_PLAYLISTS) its title
matches, creating the playlist if needed. `home-remove` takes a playlist's section off the home page
(the playlist itself stays).

`playlist-fill` adds every public full-length video of one track (explainer or kids; never
Shorts) that is not in the playlist yet, oldest first.

`delete --video ID1,ID2 --confirm N` deletes those videos from YouTube for good (no undo; 50 quota units
each). It prints each title first, refuses a video that is not on this channel, and does nothing unless
N equals the number of IDs. With --dry-run it only lists them.

`retitle --video ID --title "New title"` renames one of the channel's videos and keeps its description,
tags and category. It prints the old title so it can be put back. With --dry-run it only prints.

`reach-job` starts YouTube's daily reach report (thumbnail impressions and click rate).

`status` only reads. The others change the channel and say what they did.
The channel trailer is not handled here: setting it means rewriting the channel's whole
branding block (name, description, keywords, banner), which is safer done in YouTube Studio.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agents.upload_agent import UploadAgent  # noqa: E402


def status(yt) -> None:
    ch = yt.channels().list(part="snippet,status,statistics,brandingSettings", mine=True).execute()["items"][0]
    st, stats = ch.get("status", {}), ch.get("statistics", {})
    print(f"Channel        : {ch['snippet']['title']} ({ch['id']})")
    print(f"Subscribers    : {stats.get('subscriberCount', '?')}   Views: {stats.get('viewCount', '?')}   "
          f"Videos: {stats.get('videoCount', '?')}")
    print(f"Long uploads   : {st.get('longUploadsStatus', '?')}  (\"allowed\" = phone-verified)")
    print(f"Made for kids  : {st.get('madeForKids', '?')}")
    print(f"Trailer video  : {ch.get('brandingSettings', {}).get('channel', {}).get('unsubscribedTrailer') or 'not set'}")
    print("Playlists:")
    for p in yt.playlists().list(part="snippet,contentDetails", mine=True, maxResults=50).execute().get("items", []):
        print(f"  - {p['snippet']['title']}  ({p['contentDetails']['itemCount']} videos, {p['id']})")
    print("Home page sections:")
    for s in yt.channelSections().list(part="snippet,contentDetails", mine=True).execute().get("items", []):
        print(f"  - position {s['snippet'].get('position')}: {s['snippet']['type']} "
              f"{s.get('contentDetails', {}).get('playlists', '')}")


def playlist_add(agent: UploadAgent, video: str, playlist: str) -> None:
    pid = agent._find_playlist(playlist) or agent._create_playlist(playlist)
    items = agent.youtube.playlistItems().list(part="snippet", playlistId=pid, maxResults=50).execute().get("items", [])
    if any(i["snippet"]["resourceId"].get("videoId") == video for i in items):
        print(f"Already in '{playlist}': {video}")
        return
    agent._add_to_playlist(video, pid)
    print(f"Added {video} to '{playlist}' ({pid})")


def home_section(agent: UploadAgent, playlist: str) -> None:
    yt = agent.youtube
    pid = agent._find_playlist(playlist)
    if not pid:
        sys.exit(f"No playlist titled '{playlist}' on the channel")
    for s in yt.channelSections().list(part="snippet,contentDetails", mine=True).execute().get("items", []):
        if pid in s.get("contentDetails", {}).get("playlists", []):
            print(f"'{playlist}' is already a home page section")
            return
    yt.channelSections().insert(
        part="snippet,contentDetails",
        body={"snippet": {"type": "singlePlaylist"}, "contentDetails": {"playlists": [pid]}},
    ).execute()
    print(f"Added '{playlist}' as a home page section")


def home_first(agent: UploadAgent, playlist: str) -> None:
    """Move this playlist's home page section to the top (position 0)."""
    yt = agent.youtube
    pid = agent._find_playlist(playlist)
    if not pid:
        sys.exit(f"No playlist titled '{playlist}' on the channel")
    for s in yt.channelSections().list(part="snippet,contentDetails", mine=True).execute().get("items", []):
        if pid in s.get("contentDetails", {}).get("playlists", []):
            if s["snippet"].get("position") == 0:
                print(f"'{playlist}' is already the first home page section")
                return
            s["snippet"]["position"] = 0
            yt.channelSections().update(part="snippet,contentDetails",
                                        body={"id": s["id"], "snippet": s["snippet"],
                                              "contentDetails": s["contentDetails"]}).execute()
            print(f"Moved '{playlist}' to the top of the home page")
            return
    sys.exit(f"'{playlist}' is not a home page section yet; run home-section first")


def track_of(title: str) -> str:
    """'kids', 'explainer' or 'short' from an upload's title."""
    if "#shorts" in title.lower():
        return "short"
    return "kids" if "Explained Like You're 5" in title else "explainer"


def playlist_fill(agent: UploadAgent, playlist: str, track: str) -> None:
    from scripts.link_comments import channel_uploads
    yt = agent.youtube
    pid = agent._find_playlist(playlist) or agent._create_playlist(playlist)
    have, token = set(), None
    while True:
        res = yt.playlistItems().list(part="snippet", playlistId=pid, maxResults=50, pageToken=token).execute()
        have |= {i["snippet"]["resourceId"].get("videoId") for i in res.get("items", [])}
        token = res.get("nextPageToken")
        if not token:
            break
    _, videos = channel_uploads(yt)
    todo = [v for v in reversed(videos)   # uploads come newest first
            if v["privacy"] == "public" and track_of(v["title"]) == track and v["id"] not in have]
    for v in todo:
        agent._add_to_playlist(v["id"], pid)
        print(f"Added {v['id']} ({v['title'][:60]}) to '{playlist}'")
    print(f"Done: {len(todo)} added, {len(have)} were already in '{playlist}'.")


def topic_fill(agent: UploadAgent, dry_run: bool) -> None:
    from agents.upload_agent import topic_playlists
    from config import config
    from scripts.link_comments import channel_uploads
    yt = agent.youtube
    _, videos = channel_uploads(yt, limit=1000)   # the default 200 stops before the oldest explainers
    seen: set = set()
    explainers = [v for v in reversed(videos) if v["privacy"] == "public" and track_of(v["title"]) == "explainer"
                  and not (v["id"] in seen or seen.add(v["id"]))]
    for name in config.TOPIC_PLAYLISTS:
        want = [v for v in explainers if name in topic_playlists(v["title"])]
        print(f"\n{name}: {len(want)} videos")
        for v in want:
            print(f"  {v['id']}  {v['title'][:70]}")
        if dry_run or not want:
            continue
        pid = agent._find_playlist(name)
        have, token = set(), None
        if not pid:   # a playlist YouTube has just made cannot be read for a few seconds: it is empty anyway
            pid, token = agent._create_playlist(name), "new"
        while token != "new":
            res = yt.playlistItems().list(part="snippet", playlistId=pid, maxResults=50, pageToken=token).execute()
            have |= {i["snippet"]["resourceId"].get("videoId") for i in res.get("items", [])}
            token = res.get("nextPageToken")
            if not token:
                break
        todo = [v for v in want if v["id"] not in have]
        for v in todo:
            agent._add_to_playlist(v["id"], pid)
        print(f"  -> added {len(todo)}, {len(have)} were already there")


def home_remove(agent: UploadAgent, playlist: str) -> None:
    yt = agent.youtube
    pid = agent._find_playlist(playlist)
    if not pid:
        sys.exit(f"No playlist titled '{playlist}' on the channel")
    for s in yt.channelSections().list(part="snippet,contentDetails", mine=True).execute().get("items", []):
        if pid in s.get("contentDetails", {}).get("playlists", []):
            yt.channelSections().delete(id=s["id"]).execute()
            print(f"Removed the '{playlist}' section from the home page (the playlist stays)")
            return
    print(f"'{playlist}' is not on the home page")


REACH_REPORT = "channel_reach_basic_a1"   # thumbnail impressions and click rate, per video per day


def reach_job(agent: UploadAgent) -> None:
    """Ask YouTube (Reporting API, free) to start writing the daily reach report. Thumbnail click rate
    exists only there; the Analytics API refuses it. The first files appear about two days later."""
    from googleapiclient.discovery import build
    yr = build("youtubereporting", "v1", credentials=agent.youtube._http.credentials)
    for j in yr.jobs().list().execute().get("jobs", []):
        if j.get("reportTypeId") == REACH_REPORT:
            print(f"Reach report job already exists: {j['id']} (since {j.get('createTime')})")
            return
    j = yr.jobs().create(body={"reportTypeId": REACH_REPORT, "name": "Run It Local reach"}).execute()
    print(f"Created reach report job {j['id']}: first files in about two days")


def delete(yt, ids: list, confirm: int, dry_run: bool) -> None:
    if not ids:
        sys.exit("delete needs --video ID1,ID2,...")
    if not dry_run and confirm != len(ids):
        sys.exit(f"delete: --confirm must be {len(ids)} (the number of videos) — nothing deleted")
    mine = yt.channels().list(part="id", mine=True).execute()["items"][0]["id"]
    found = {v["id"]: v for v in yt.videos().list(part="snippet", id=",".join(ids), maxResults=50)
             .execute().get("items", [])}
    for vid in ids:
        v = found.get(vid)
        if not v:
            print(f"  not found (already gone?): {vid}")
            continue
        if v["snippet"]["channelId"] != mine:
            print(f"  not on this channel, skipped: {vid}")
            continue
        title = v["snippet"]["title"]
        if dry_run:
            print(f"  would delete {vid}: {title}")
            continue
        yt.videos().delete(id=vid).execute()
        print(f"  deleted {vid}: {title}")


def retitle(yt, vid: str, title: str, dry_run: bool) -> None:
    title = title.strip()
    if not vid or not title or len(title) > 100 or "<" in title or ">" in title:
        sys.exit("retitle needs --video and a --title of 1-100 characters without < or >")
    mine = yt.channels().list(part="id", mine=True).execute()["items"][0]["id"]
    items = yt.videos().list(part="snippet", id=vid).execute().get("items", [])
    if not items or items[0]["snippet"]["channelId"] != mine:
        sys.exit(f"retitle: {vid} is not a video on this channel")
    sn = items[0]["snippet"]
    print(f"  old title: {sn['title']}")
    print(f"  new title: {title}")
    if dry_run or sn["title"] == title:
        return
    body = {"id": vid, "snippet": {"title": title, "categoryId": sn["categoryId"],
                                   "description": sn.get("description", ""), "tags": sn.get("tags", [])}}
    for keep in ("defaultLanguage", "defaultAudioLanguage"):
        if sn.get(keep):
            body["snippet"][keep] = sn[keep]
    yt.videos().update(part="snippet", body=body).execute()
    print(f"  renamed {vid}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["status", "playlist-add", "home-section", "home-first", "playlist-fill",
                                       "topic-fill", "home-remove", "reach-job", "delete", "retitle"])
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--video", default="")
    ap.add_argument("--playlist", default="")
    ap.add_argument("--track", default="explainer", choices=["explainer", "kids"])
    ap.add_argument("--title", default="")
    ap.add_argument("--confirm", type=int, default=0, help="delete: the number of videos, typed again")
    a = ap.parse_args()
    agent = UploadAgent()
    if a.action == "status":
        status(agent.youtube)
    elif a.action == "playlist-add":
        if not (a.video and a.playlist):
            sys.exit("playlist-add needs --video and --playlist")
        playlist_add(agent, a.video, a.playlist)
    elif a.action == "playlist-fill":
        if not a.playlist:
            sys.exit("playlist-fill needs --playlist")
        playlist_fill(agent, a.playlist, a.track)
    elif a.action == "topic-fill":
        topic_fill(agent, a.dry_run)
    elif a.action == "delete":
        delete(agent.youtube, [v.strip() for v in a.video.split(",") if v.strip()], a.confirm, a.dry_run)
    elif a.action == "retitle":
        retitle(agent.youtube, a.video, a.title, a.dry_run)
    elif a.action == "reach-job":
        reach_job(agent)
    elif a.action == "home-remove":
        if not a.playlist:
            sys.exit("home-remove needs --playlist")
        home_remove(agent, a.playlist)
    else:
        if not a.playlist:
            sys.exit(f"{a.action} needs --playlist")
        (home_first if a.action == "home-first" else home_section)(agent, a.playlist)


if __name__ == "__main__":
    main()
