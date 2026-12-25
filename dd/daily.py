"""One lesson: write -> voice -> render -> website data -> release files.

python -m dd.daily --track java             # next Java day (docs/state.json)
python -m dd.daily --track ai --day 0       # AI track intro (hand-written script)
python -m dd.daily --track java --day 5 --no-video
"""
import argparse
import json
import logging
import re
import urllib.request

from . import plan

ROOT = plan.ROOT
DOCS = ROOT / "docs"
SITE = "https://rahulsahu8767.github.io/devdhaaba/"
CHANNEL_ID = "UCiIaCV5dWFYpsfM139dIHRg"
log = logging.getLogger("daily")


def tag_of(track: str, n: int) -> str:
    return f"{track}-day{n:03d}"


def load_state() -> dict:
    p = DOCS / "state.json"
    st = json.loads(p.read_text()) if p.exists() else {}
    return {t: st.get(t, 0) for t in plan.TRACKS}


def lesson_for(track: str, n: int) -> dict:
    cached = DOCS / track / "lessons" / f"day{n:03d}.json"
    if n == 0:
        data = json.loads((ROOT / "syllabus" / f"{track}_day000.json").read_text(encoding="utf-8"))
        data["day"] = {"day": 0, "week": 0, "slot": 0, "kind": "intro", "track": track, "week_title": "Shuruaat",
                       "phase": "Intro", "title": data.get("title", "Roadmap Intro"), "points": [s["point"] for s in data["sections"]]}
        data.setdefault("recap", [])
        return data
    if cached.exists():
        return json.loads(cached.read_text(encoding="utf-8"))
    from .writer import write_day
    days = plan.load(track)
    tomorrow = days[n]["title"] if n < len(days) else "course khatam! ab apply karo"
    return write_day(days[n - 1], tomorrow)


def norm_say(say: list) -> list[dict]:
    lines = []
    for ln in say or []:
        if isinstance(ln, str):
            ln = {"hi": ln, "en": ln}
        if isinstance(ln, dict) and str(ln.get("hi", "")).strip():
            lines.append({"hi": ln["hi"].strip(), "en": str(ln.get("en") or ln["hi"]).strip()})
    return lines or [{"hi": "...", "en": "..."}]


def scenes_of(data: dict) -> tuple[list[dict], list[tuple[int, str]]]:
    d = data["day"]
    scenes, chapters = [], []
    if d["day"] > 0:
        kick = {"project": "PROJECT DAY", "dsa": "PRACTICE DAY"}.get(d["kind"], "LESSON")
        scenes.append({"type": "title", "kicker": f"WEEK {d['week']} • DAY {d['day']} • {kick}", "title": d["title"],
                       "bullets": [re.split(r"[:(,]", p)[0][:34] for p in d["points"][:5]],
                       "say": [{"hi": f"Day {d['day']}. आज का topic है: {d['title']}।", "en": f"Day {d['day']}. Aaj ka topic: {d['title']}."},
                               {"hi": "Notes, quiz और practice task website पर हैं, link description में है।",
                                "en": "Notes, quiz aur practice task website par hain, link description mein hai."}]})
        chapters.append((0, "Intro"))
    for i, sec in enumerate(data["sections"], 1):
        label = f"{i}. {re.split(r'[:;(]', sec['point'])[0].strip()[:40]}"
        chapters.append((len(scenes), label))
        scenes += [dict(s, chapter=label) for s in sec["scenes"]]
    if data.get("recap"):
        chapters.append((len(scenes), "Recap + Practice"))
        scenes += [dict(s, chapter="Recap") for s in data["recap"]]
    for s in scenes:
        s["say"] = norm_say(s["say"])
    return scenes, chapters


def stamp(t: float) -> str:
    t = int(t)
    return f"{t // 3600}:{t % 3600 // 60:02d}:{t % 60:02d}" if t >= 3600 else f"{t // 60}:{t % 60:02d}"


def seo(data: dict, chapters: list, timings: list) -> dict:
    """YouTube title / description / tags. Title always starts with the track + day so viewers (and the
    website's RSS sync) can find the series order; the rest is the AI's keyword-first title."""
    d, tr = data["day"], plan.TRACKS[data["day"]["track"]]
    n = d["day"]
    if n == 0:
        title = data["yt_title"]
    else:
        title = f"{tr['prefix']} {n}: {data['yt_title']}"
        if len(title) > 95:
            title = title[:95].rsplit(" ", 1)[0]
    link = f"{SITE}#/{d['track']}/day/{n}"
    learn = data.get("yt_learn") or [re.split(r"[:;(]", p)[0].strip() for p in d["points"]]
    lines = [data.get("yt_hook") or data.get("summary", ""), "",
             f"📘 Is lesson ke Notes + Quiz + Doubt box: {link}",
             f"▶️ Poori playlist ({tr['name']}): https://www.youtube.com/@DevDhaaba/playlists", "",
             "✅ Is video mein seekhoge:"] + [f"• {x}" for x in learn] + ["", "⏱️ Chapters"]
    lines += [f"{stamp(0 if i == 0 else timings[s][0])} {name}" for i, (s, name) in enumerate(chapters)]
    if d["kind"] != "intro":
        lines += ["", f"🛠️ Practice task aur interview questions website par hain: {link}"]
    lines += ["", f"DevDhaaba: free {tr['name']} course, Hinglish (Hindi) mein. Roz naya lesson, har hafte ek project.",
              "Voice aur slides automation se bante hain (AI-assisted). Galti dikhe to comment karo.", "",
              f"Lesson code: {tag_of(d['track'], n)}", "",
              "#" + ("java #springboot" if d["track"] == "java" else "ai #python") + " #hindi #devdhaaba"]
    tags = list(dict.fromkeys([*data.get("yt_tags", []), *tr["keywords"], "devdhaaba", "hindi"]))
    while sum(len(t) + 3 for t in tags) > 480:
        tags.pop()
    return {"title": title, "description": "\n".join(lines)[:4900], "tags": tags}


def site_data(data: dict) -> None:
    d = data["day"]
    tdir = DOCS / d["track"]
    (tdir / "lessons").mkdir(parents=True, exist_ok=True)
    (tdir / "lessons" / f"day{d['day']:03d}.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    idx_p = tdir / "index.json"
    idx = json.loads(idx_p.read_text(encoding="utf-8")) if idx_p.exists() else {}
    keys = ("day", "week", "kind", "title", "week_title", "phase")
    intro = {"day": 0, "week": 0, "kind": "intro", "title": "Roadmap Intro", "week_title": "Shuruaat", "phase": "Intro"}
    days = [intro] + [{k: x[k] for k in keys} for x in plan.load(d["track"])]
    ready = sorted(set(idx.get("ready", [])) | {d["day"]})
    tr = plan.TRACKS[d["track"]]
    idx_p.write_text(json.dumps({"name": tr["name"], "days": days, "ready": ready}, ensure_ascii=False), encoding="utf-8")


def refresh_videos() -> None:
    """'java-12' -> YouTube id, read from the channel's public RSS feed (the description carries the lesson code)."""
    vp = DOCS / "videos.json"
    vids = json.loads(vp.read_text()) if vp.exists() else {}
    try:
        xml = urllib.request.urlopen(f"https://www.youtube.com/feeds/videos.xml?channel_id={CHANNEL_ID}", timeout=30).read().decode()
    except Exception as exc:  # noqa: BLE001
        log.warning("rss: %s", exc)
        return
    for entry in xml.split("<entry>")[1:]:
        vid = re.search(r"<yt:videoId>([\w-]+)</yt:videoId>", entry)
        code = re.search(r"Lesson code: (\w+)-day(\d+)", entry)
        if vid and code:
            vids[f"{code.group(1)}-{int(code.group(2))}"] = vid.group(1)
    DOCS.mkdir(exist_ok=True)
    vp.write_text(json.dumps(vids), encoding="utf-8")


START = "2026-12-26"   # Day 1 goes live on this date (IST); one lesson per track per day after that
BUFFER = 6             # build up to this many days ahead, so a failed build never stops the daily upload


def target_day() -> int:
    import datetime as dt
    today = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=5, minutes=30)).date()
    return max(0, (today - dt.date.fromisoformat(START)).days + 1) + BUFFER


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s: %(message)s")
    ap = argparse.ArgumentParser()
    ap.add_argument("--track", default="java", choices=list(plan.TRACKS))
    ap.add_argument("--day", type=int)
    ap.add_argument("--no-video", action="store_true")
    a = ap.parse_args()
    state = load_state()
    n = state[a.track] if a.day is None else a.day
    if n > len(plan.load(a.track)):
        log.info("track %s finished", a.track)
        raise SystemExit(3)
    if a.day is None and n > target_day():
        log.info("track %s: %d days ready ahead, nothing to build", a.track, BUFFER)
        raise SystemExit(3)
    out = ROOT / "out" / a.track
    out.mkdir(parents=True, exist_ok=True)
    refresh_videos()
    data = lesson_for(a.track, n)
    site_data(data)
    tr = plan.TRACKS[a.track]
    meta = {"track": a.track, "day": n, "tag": tag_of(a.track, n), "playlist": tr["playlist"], "playlist_desc": tr["playlist_desc"]}
    if not a.no_video:
        from . import render, voice
        scenes, chapters = scenes_of(data)
        audio, timings = voice.speak(scenes, out / "tts", seed=n)
        voice.write_wav(out / "voice.wav", audio)
        head = f"{tr['name']}  •  Intro" if n == 0 else f"Week {data['day']['week']}  •  Day {n}"
        render.render(scenes, timings, out / "voice.wav", out / "video.mp4", head, out / "frames")
        render.thumbnail(n, data.get("thumb_title") or data["day"]["title"],
                         data.get("thumb_tag") or data["day"]["week_title"], out / "thumb.jpg", track=tr["name"])
        meta.update(seo(data, chapters, timings), minutes=round(timings[-1][-1] / 60, 1))
    (out / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    if a.day is None:
        state[a.track] = n + 1
        (DOCS / "state.json").write_text(json.dumps(state), encoding="utf-8")
    log.info("done %s day %d", a.track, n)


if __name__ == "__main__":
    main()
