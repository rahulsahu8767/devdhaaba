"""Sunday video: "<Role>: 60 Must-Do Technical MCQs" (syllabus/mcq_roles.txt, one role a week, then Part 2...).

Questions are in English (interview / online-assessment style), the explanation is Hinglish.
Every 'guess the output' question is run for real and dropped if its marked answer is not the
real output; every other question is answered again by the AI without the key and dropped if the
two answers differ. docs/mcq/history.json keeps all questions so a later part never repeats one.

python -m dd.mcq             # next week (docs/mcq/state.json)
python -m dd.mcq --n 1       # (re)make week 1
"""
import argparse
import datetime as dt
import json
import logging
import re

from . import runcode
from .plan import ROOT
from .story import VOICE_RULES, WORK, cached, say
from .writer import ask

log = logging.getLogger("mcq")
DOCS = ROOT / "docs" / "mcq"
ROLES = ROOT / "syllabus" / "mcq_roles.txt"
TARGET, MIN_KEEP = 60, 36
PLAYLIST = "Must-Do Technical MCQs by Role (Hindi) | Interview Preparation | DevDhaaba"
PLAYLIST_DESC = ("Har Ravivar ek job role ke 60 must-do technical MCQs: Java Full Stack, AI Engineer, Python, React, AI/ML, Node.js, "
                 "FDE, SQL, Data Science, DevOps aur bahut kuch. Sawaal English mein, jawab aur concept Hinglish mein.")

GEN = """{rules}

You write interview MCQs for the job role: {role} (Part {part}). Area: {area}.
Write {k} NEW multiple-choice questions at real interview / online-assessment level: about 30% easy, 50% medium, 20% hard.
Question and options in clear ENGLISH. If the area is a programming language, at least half must be "guess the output"
questions with a COMPLETE runnable program in "code" (Java: public class Main with main; Python: a script; JavaScript: a
Node.js script), max 12 lines, and the correct option must be EXACTLY what the program prints.
Do NOT repeat or rephrase these already-used questions: {used}

Reply with ONLY JSON: {{"questions": [{{"q": "English question", "code": "" or program, "lang": "java"/"python"/"javascript"/"sql"/"",
 "options": ["4 short options"], "answer": 0-3, "level": "easy"/"medium"/"hard", "concept": "concept name, max 5 words",
 "say": [4-7 lines: Hinglish explanation: sahi jawab kyun, baaki options galat kyun, aur concept simple shabdon mein, ek real example]}}]}}"""

CHECK = """Answer these multiple-choice questions yourself. Think carefully; give the index (0-3) of the correct option.
{qs}
Reply with ONLY JSON: {{"answers": [index for each question, in order]}}"""


def roles() -> list[tuple[str, list[str]]]:
    out = []
    for raw in ROLES.read_text(encoding="utf-8").splitlines():
        if raw.strip() and not raw.startswith("#"):
            name, areas = [p.strip() for p in raw.split("|", 1)]
            out.append((name, [a.strip() for a in areas.split(",") if a.strip()]))
    return out


def history() -> list[dict]:
    p = DOCS / "history.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []


def key(q: str) -> str:
    return re.sub(r"[^a-z0-9]", "", q.lower())[:90]


def valid(q: dict) -> bool:
    return (isinstance(q, dict) and str(q.get("q", "")).strip() and isinstance(q.get("options"), list) and len(q["options"]) == 4
            and isinstance(q.get("answer"), int) and 0 <= q["answer"] <= 3 and len(set(map(str, q["options"]))) == 4)


def verify(batch: list[dict]) -> list[dict]:
    keep, ask_back = [], []
    for q in batch:
        if not valid(q):
            continue
        if q.get("code") and runcode.runnable(q.get("lang", "")):
            real = runcode.run(q["code"], q["lang"])
            if real is not None and runcode.norm(q["options"][q["answer"]]) == real:
                keep.append(q)
            else:
                log.info("dropped (real output %r): %s", real, q["q"][:70])
        else:
            ask_back.append(q)
    if ask_back:
        qs = "\n".join(f"{i}. {q['q']}\n{q.get('code', '')}\nOptions: " + " | ".join(f"{j}) {o}" for j, o in enumerate(q["options"]))
                       for i, q in enumerate(ask_back))
        try:
            ans = ask(CHECK.format(qs=qs), 2000).get("answers", [])
        except Exception as exc:  # noqa: BLE001 - no second opinion: drop them rather than risk a wrong key
            log.warning("check failed: %s", exc)
            ans = []
        for q, a in zip(ask_back, ans):
            if a == q["answer"]:
                keep.append(q)
            else:
                log.info("dropped (2nd answer %s vs %s): %s", a, q["answer"], q["q"][:70])
    return keep


def build(n: int) -> dict:
    rs = roles()
    role, areas = rs[(n - 1) % len(rs)]
    part = (n - 1) // len(rs) + 1
    WORK["dir"] = DOCS / "work" / f"week{n:03d}"
    seen = {key(h["q"]) for h in history() if h["n"] != n}
    used_role = [h["q"] for h in history() if h["role"] == role and h["n"] != n][-80:]
    per = -(-TARGET // len(areas))  # ceil, so the video reaches 60 after drops are capped
    got: list[dict] = []
    for ai, area in enumerate(areas):
        batch = cached(f"area{ai:02d}", lambda area=area: verify(
            ask(GEN.format(rules=VOICE_RULES, role=role, part=part, area=area, k=per + 2,
                           used="; ".join(used_role)[:3000] or "none"), 12000).get("questions", [])))
        fresh = []
        for q in batch:
            if key(q["q"]) not in seen:
                seen.add(key(q["q"]))
                fresh.append(dict(q, area=area))
        got += fresh[:per]
    got = got[:TARGET]
    if len(got) < MIN_KEEP:
        raise RuntimeError(f"only {len(got)} verified questions")
    return {"n": n, "role": role, "part": part, "questions": got}


def scenes_of(d: dict) -> tuple[list[dict], list[tuple[int, str]]]:
    role, qs = d["role"], d["questions"]
    total = len(qs)
    sc = [{"type": "title", "kicker": f"MUST-DO TECHNICAL MCQs • PART {d['part']}", "title": f"{role}: {total} sawaal",
           "bullets": list(dict.fromkeys(q["area"] for q in qs))[:5], "chapter": "Intro",
           "say": [{"hi": f"अगर तुम {role} का interview देने वाले हो, तो ये {total} सवाल must-do हैं।",
                    "en": f"Agar tum {role} ka interview dene wale ho, to ye {total} sawaal must-do hain."},
                   {"hi": "हर सवाल के बाद पाँच second रुको, खुद जवाब सोचो, फिर explanation देखो।",
                    "en": "Har sawaal ke baad paanch second ruko, khud jawab socho, phir explanation dekho."},
                   {"hi": "Score गिनते रहना: पचास से ज़्यादा सही, तो तुम interview के लिए ready हो।",
                    "en": "Score ginte rehna: 50 se zyada sahi, to tum interview ke liye ready ho."},
                   {"hi": "Guess the output वाले हर सवाल का code असली में चलाकर check किया गया है।",
                    "en": "Guess the output wale har sawaal ka code asli mein chala ke check kiya gaya hai."}]}]
    ch = [(0, "Intro")]
    last = None
    for i, q in enumerate(qs, 1):
        if q["area"] != last:
            ch.append((len(sc), q["area"][:40]))
            last = q["area"]
        letter = "ABCD"[q["answer"]]
        lines = [{"hi": f"सवाल {i}. {q['q']}", "en": f"Q{i}. {q['q']}"},
                 {"hi": "सोचो... पाँच second।", "en": "Socho... 5 second."},
                 {"hi": f"सही जवाब है option {letter}: {q['options'][q['answer']]}", "en": f"Sahi jawab: {letter}) {q['options'][q['answer']]}"}]
        sc.append({"type": "mcq", "no": i, "total": total, "area": q["area"], "level": q.get("level", ""), "q": q["q"],
                   "code": q.get("code", ""), "lang": q.get("lang", ""), "options": [str(o) for o in q["options"]], "answer": q["answer"],
                   "concept": q.get("concept", ""), "reveal": 2, "chapter": f"{i}/{total} • {q['area'][:24]}", "say": lines + say(q.get("say"))})
    ch.append((len(sc), "Score + next steps"))
    sc.append({"type": "bullets", "title": "Tumhara score?", "chapter": "Outro",
               "bullets": [f"{round(total * .85)}+ : interview ready", f"{round(total * .6)}-{round(total * .85)} : weak areas revise karo",
                           f"{round(total * .6)} se kam : basics se shuru karo", "Galat wale sawaal notes mein likho"],
               "say": [{"hi": "कमेंट में अपना score लिखो, और जो सवाल गलत हुए उनका concept दोबारा पढ़ो।",
                        "en": "Comment mein apna score likho, aur jo sawaal galat hue unka concept dobara padho."},
                       {"hi": "हर रविवार एक नए role के सवाल आते हैं, और रोज़ story coding के तीन सवाल।",
                        "en": "Har Ravivar ek naye role ke sawaal aate hain, aur roz Story Coding ke teen sawaal."}]})
    return sc, ch


def seo(d: dict, chapters, timings) -> dict:
    from .daily import stamp
    role, total = d["role"], len(d["questions"])
    title = f"{role}: {total} Must-Do Technical MCQs (Hindi) | Interview Questions" + (f" Part {d['part']}" if d["part"] > 1 else "")
    areas = list(dict.fromkeys(q["area"] for q in d["questions"]))
    lines = [f"{role} interview ki taiyari: {total} must-do technical MCQs, Hinglish explanation ke saath. "
             f"Topics: {', '.join(areas[:8])}.", "",
             "✅ Har sawaal: English question, 5 second socho, sahi jawab, aur concept simple shabdon mein.",
             "✅ Guess the output wale sawaalon ka code asli mein chala ke check kiya gaya hai.", "", "⏱️ Chapters"]
    lines += [f"{stamp(0 if i == 0 else timings[s][0])} {name}" for i, (s, name) in enumerate(chapters)]
    lines += ["", f"▶️ Playlist: https://www.youtube.com/@DevDhaaba/playlists", "",
              "Voice aur slides automation se bante hain (AI-assisted). Galti dikhe to comment karo.", "",
              f"Lesson code: mcq-day{d['n']:03d}", "", "#interviewquestions #mcq #hindi #devdhaaba"]
    tags = list(dict.fromkeys([f"{role} interview questions", f"{role} mcq", f"{role} interview questions in hindi",
                               "technical mcq", "interview preparation hindi", "guess the output", *areas[:8], "devdhaaba"]))
    while sum(len(t) + 3 for t in tags) > 480:
        tags.pop()
    return {"title": title[:100], "description": "\n".join(lines)[:4900], "tags": tags}


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s: %(message)s")
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int)
    ap.add_argument("--no-video", action="store_true")
    a = ap.parse_args()
    sp = DOCS / "state.json"
    st = json.loads(sp.read_text()) if sp.exists() else {"next": 1}
    today = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=5, minutes=30)).date().isoformat()
    if a.n is None and st.get("built") == today:
        log.info("this week's MCQ video is already built")
        raise SystemExit(3)
    n = a.n or st["next"]
    out = ROOT / "out" / "mcq"
    out.mkdir(parents=True, exist_ok=True)
    d = build(n)
    scenes, chapters = scenes_of(d)
    meta = {"track": "mcq", "day": n, "tag": f"mcq-day{n:03d}", "playlist": PLAYLIST, "playlist_desc": PLAYLIST_DESC}
    if not a.no_video:
        from . import render, render_story, voice  # noqa: F401
        audio, timings = voice.speak(scenes, out / "tts", seed=n)
        voice.write_wav(out / "voice.wav", audio)
        render.render(scenes, timings, out / "voice.wav", out / "video.mp4", f"Technical MCQs  •  {d['role']}", out / "frames")
        render.thumbnail(len(d["questions"]), d["role"], "Must-Do Technical MCQs  •  Hindi", out / "thumb.jpg",
                         track=f"Part {d['part']}", label=f"{len(d['questions'])} MCQs")
        meta.update(seo(d, chapters, timings), minutes=round(timings[-1][-1] / 60, 1))
        if meta["minutes"] < 25:
            raise SystemExit(f"quality gate: only {meta['minutes']} min, not releasing")
    (out / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    DOCS.mkdir(parents=True, exist_ok=True)
    hist = [h for h in history() if h["n"] != n] + [{"n": n, "role": d["role"], "q": q["q"]} for q in d["questions"]]
    (DOCS / "history.json").write_text(json.dumps(hist, ensure_ascii=False, indent=1), encoding="utf-8")
    (DOCS / f"week{n:03d}.json").write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    if a.n is None:
        sp.write_text(json.dumps({"next": n + 1, "built": today}))
    log.info("done mcq week %d (%s, %d questions)", n, d["role"], len(d["questions"]))


if __name__ == "__main__":
    main()
