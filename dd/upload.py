"""Uploads built lessons (releases java-dayNNN / ai-dayNNN of this repo) to the DevDhaaba YouTube channel.
Per track per IST day: the intro plus at most one lesson. data/uploaded.json remembers what is on YouTube;
docs/videos.json gets the video id so the website embeds it right away.
Secrets: YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN (made once with tools/yt_login.py)."""
import json
import os
import sys
from pathlib import Path

import requests

REPO = "rahulsahu8767/devdhaaba"
ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "data" / "uploaded.json"
WORK = ROOT / "out" / "upload"
GH = {"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}"} if os.environ.get("GITHUB_TOKEN") else {}
VIDEOS = ROOT / "docs" / "videos.json"


def yt_client():
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    env = os.environ.get
    creds = Credentials(None, refresh_token=env("YT_REFRESH_TOKEN"), client_id=env("YT_CLIENT_ID"),
                        client_secret=env("YT_CLIENT_SECRET"), token_uri="https://oauth2.googleapis.com/token")
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def playlist_id(yt, meta: dict, state: dict) -> str | None:
    """One playlist per track, created on first use. Needs the youtube/force-ssl scope; skipped if missing."""
    name = meta.get("playlist")
    if not name:
        return None
    if name in state["playlists"]:
        return state["playlists"][name]
    try:
        for pl in yt.playlists().list(part="snippet", mine=True, maxResults=50).execute().get("items", []):
            if pl["snippet"]["title"] == name:
                state["playlists"][name] = pl["id"]
                return pl["id"]
        pl = yt.playlists().insert(part="snippet,status", body={
            "snippet": {"title": name, "description": meta.get("playlist_desc", ""), "defaultLanguage": "hi"},
            "status": {"privacyStatus": "public"}}).execute()
        state["playlists"][name] = pl["id"]
        return pl["id"]
    except Exception as exc:  # noqa: BLE001
        print("playlist skipped:", type(exc).__name__, str(exc)[:200])
        return None


def upload_one(yt, rel: dict, state: dict) -> None:
    from googleapiclient.http import MediaFileUpload
    WORK.mkdir(parents=True, exist_ok=True)
    files = {}
    for a in rel["assets"]:
        p = WORK / a["name"]
        with requests.get(a["browser_download_url"], stream=True, timeout=120, headers=GH) as r:
            r.raise_for_status()
            with p.open("wb") as fh:
                for chunk in r.iter_content(1 << 20):
                    fh.write(chunk)
        files[a["name"]] = p
    if "video.mp4" not in files or "meta.json" not in files:
        print(rel["tag_name"], "assets missing")
        return
    meta = json.loads(files["meta.json"].read_text(encoding="utf-8"))
    clean = lambda s: s.replace("<", "(").replace(">", ")")  # YouTube rejects angle brackets
    body = {"snippet": {"title": clean(meta["title"])[:100], "description": clean(meta.get("description", "")),
                        "tags": meta.get("tags", []), "categoryId": "27", "defaultLanguage": "hi", "defaultAudioLanguage": "hi"},
            "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True}}
    import datetime as dt
    when = meta.get("publish_at")
    if when and dt.datetime.fromisoformat(when.replace("Z", "+00:00")) > dt.datetime.now(dt.timezone.utc) + dt.timedelta(minutes=15):
        body["status"].update(privacyStatus="private", publishAt=when)  # Shorts go live at their slot time
    req = yt.videos().insert(part="snippet,status", body=body,
                             media_body=MediaFileUpload(str(files["video.mp4"]), mimetype="video/mp4", resumable=True, chunksize=16 << 20))
    resp = None
    while resp is None:
        _, resp = req.next_chunk(num_retries=5)
    vid = resp["id"]
    if "thumb.jpg" in files:
        try:
            yt.thumbnails().set(videoId=vid, media_body=MediaFileUpload(str(files["thumb.jpg"]), mimetype="image/jpeg")).execute()
        except Exception as exc:  # noqa: BLE001 - custom thumbnails need a phone-verified channel
            print("thumbnail skipped:", type(exc).__name__)
    pid = playlist_id(yt, meta, state)
    if pid:
        try:
            yt.playlistItems().insert(part="snippet", body={"snippet": {"playlistId": pid,
                                      "resourceId": {"kind": "youtube#video", "videoId": vid}}}).execute()
        except Exception as exc:  # noqa: BLE001
            print("playlist add skipped:", type(exc).__name__)
    state["done"].append(rel["tag_name"])
    track, day = rel["tag_name"].split("-day")
    vids = json.loads(VIDEOS.read_text()) if VIDEOS.exists() else {}
    vids[f"{track}-{int(day)}"] = vid
    VIDEOS.write_text(json.dumps(vids))
    if int(day) > 0:
        import datetime as dt
        state["last"][track] = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=5, minutes=30)).date().isoformat()
    print("uploaded", rel["tag_name"], f"https://youtu.be/{vid}")


def channel_lessons(yt) -> dict:
    """lesson code -> [video ids, oldest first] read from the channel's own uploads (descriptions carry
    'Lesson code: java-day001'), so a lost state file can never cause a second upload."""
    import re
    ch = yt.channels().list(part="contentDetails", mine=True).execute()["items"][0]
    uploads, found, token = ch["contentDetails"]["relatedPlaylists"]["uploads"], {}, None
    for _ in range(10):
        resp = yt.playlistItems().list(part="snippet", playlistId=uploads, maxResults=50, pageToken=token).execute()
        for it in resp.get("items", []):
            m = re.search(r"Lesson code: (\w+-day\d+)", it["snippet"].get("description", ""))
            if m:
                found.setdefault(m.group(1), []).append((it["snippet"]["publishedAt"], it["snippet"]["resourceId"]["videoId"]))
        token = resp.get("nextPageToken")
        if not token:
            break
    return {k: sorted(x) for k, x in found.items()}  # code -> [(publishedAt, id)], oldest first


def main() -> None:
    STATE.parent.mkdir(parents=True, exist_ok=True)
    raw = json.loads(STATE.read_text()) if STATE.exists() else {}
    state = {"done": raw if isinstance(raw, list) else raw.get("done", []),
             "playlists": {} if isinstance(raw, list) else raw.get("playlists", {}),
             "last": {} if isinstance(raw, list) else raw.get("last", {})}
    rels = requests.get(f"https://api.github.com/repos/{REPO}/releases?per_page=100", timeout=30, headers=GH).json()
    if not isinstance(rels, list):
        print("no releases yet:", str(rels)[:120])
        return
    paused = {"ai"}  # AI (Python) playlist paused 2026-12-30: Story Coding took its daily slot
    todo = [r for r in rels if "-day" in r["tag_name"] and r["tag_name"] not in state["done"]
            and r["tag_name"].split("-day")[0] not in paused]
    # oldest day first, one per track per run (quota: shared with other channels on this Google project)
    # Per track per IST day: the intro (day 0) plus at most one lesson. Several runs a day retry until it is up.
    import datetime as dt
    today = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=5, minutes=30)).date().isoformat()
    picks = []
    sunday = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=5, minutes=30)).weekday() == 6
    for track in sorted({r["tag_name"].split("-day")[0] for r in todo}):
        if track == "story" and sunday:  # Sunday belongs to the MCQ video
            continue
        mine = sorted((r for r in todo if r["tag_name"].startswith(track + "-day")), key=lambda r: int(r["tag_name"].split("-day")[1]))
        for r in mine:
            day = int(r["tag_name"].split("-day")[1])
            if day == 0:
                picks.append(r)
            elif state["last"].get(track) != today:
                picks.append(r)
                break
    if not picks:
        print("nothing new")
        return
    if "--dry" in sys.argv:
        print("would upload", [r["tag_name"] for r in picks])
        return
    yt = yt_client()
    failed = False
    try:
        on_channel = channel_lessons(yt)
    except Exception as exc:  # noqa: BLE001 - never upload blind: that is how duplicates happen
        sys.exit(f"could not read channel uploads: {type(exc).__name__} {str(exc)[:200]}")
    if on_channel is not None:
        vids = json.loads(VIDEOS.read_text()) if VIDEOS.exists() else {}
        for code, ids in on_channel.items():
            if code not in state["done"]:
                state["done"].append(code)
            t, d = code.split("-day")
            vids[f"{t}-{int(d)}"] = ids[0][1]
            ist = (dt.datetime.fromisoformat(ids[0][0].replace("Z", "+00:00")) + dt.timedelta(hours=5, minutes=30)).date().isoformat()
            if int(d) > 0 and ist == today:
                state["last"][t] = today
            for _, extra in ids[1:]:  # same lesson uploaded twice: keep the first copy
                if os.environ.get("DEDUPE") == "1":
                    yt.videos().delete(id=extra).execute()
                    print("deleted duplicate", code, extra)
                else:
                    print("duplicate found (not deleted)", code, extra)
        VIDEOS.write_text(json.dumps(vids))
        STATE.write_text(json.dumps(state, indent=1))
        picks = [r for r in picks if r["tag_name"] not in on_channel
                 and (r["tag_name"].endswith("-day000") or state["last"].get(r["tag_name"].split("-day")[0]) != today)]
    try:
        for rel in picks:
            try:
                upload_one(yt, rel, state)
            except Exception as exc:  # noqa: BLE001 - try the next one; the next run retries this one
                print("upload failed", rel["tag_name"], type(exc).__name__, str(exc)[:300])
                failed = True
    finally:
        STATE.write_text(json.dumps(state, indent=1))
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
