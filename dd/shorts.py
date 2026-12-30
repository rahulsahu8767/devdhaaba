"""DevDhaaba Shorts: two a day (vertical 1080x1920, ~35-55 s), one question + its answer.

  am slot (08:30 IST): coding / guess the output, technical MCQ, theory concept
  pm slot (19:30 IST): English improvement, interview answer, HR answer, soft skills
Each slot is its own upload track (shortam, shortpm) with publishAt, so both go up once a day.
Code outputs are run for real; MCQs are answered a second time by the AI; anything that fails is
written again. docs/shorts/history.json keeps every topic so nothing repeats.

python -m dd.shorts               # today's two shorts
python -m dd.shorts --slot am --n 1
"""
import argparse
import datetime as dt
import json
import logging
import re
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw

from . import runcode
from .plan import ROOT
from .render import BG1, BG2, BLUE, CHAI, CREAM, GREEN, MUTED, SAFFRON, _tokens, font, wrap
from .story import VOICE_RULES, say
from .writer import ask

log = logging.getLogger("shorts")
DOCS = ROOT / "docs" / "shorts"
SW, SH = 1080, 1920
SLOTS = {"am": {"cats": ["coding", "mcq", "theory"], "time": "08:30", "track": "shortam"},
         "pm": {"cats": ["english", "interview", "hr", "softskills"], "time": "19:30", "track": "shortpm"}}
CAT = {"coding": ("GUESS THE OUTPUT", GREEN), "mcq": ("TECH MCQ", BLUE), "theory": ("CONCEPT IN 40 SEC", SAFFRON),
       "english": ("ENGLISH FIX", (244, 114, 182)), "interview": ("INTERVIEW ANSWER", (167, 139, 250)),
       "hr": ("HR QUESTION", (251, 191, 36)), "softskills": ("CAREER TIP", (45, 212, 191))}
ASK = {
    "coding": "a 'guess the output' question: a COMPLETE runnable program (rotate languages: Java with public class Main, Python, or JavaScript for Node.js), max 9 lines, tricky but fair (string concat, integer division, references, closures, mutability, operator precedence...). Give 4 options; the correct one must be EXACTLY what the program prints.",
    "mcq": "a technical interview MCQ (rotate: Java, Python, SQL, DBMS, OS, networking, React, JavaScript, Spring Boot, cloud, Git, DSA). 4 short options.",
    "theory": "one interview concept explained in 40 seconds (e.g. 'How does HashMap work internally?', 'What is a deadlock?', 'REST vs GraphQL'). answer_text = the crisp interview answer, points = 3 key points.",
    "english": "a common English mistake Indian freshers make in interviews/emails/office chats. wrong = the wrong sentence, right = the correct sentence, points = 2 more natural ways to say it.",
    "interview": "a common fresher interview question (non-technical or project-related, e.g. 'Walk me through your project'). answer_text = a strong sample answer (3-4 short sentences), points = 3 do's/don'ts.",
    "hr": "a common HR round question (salary expectation, weakness, why should we hire you, relocation, gaps...). answer_text = an honest, smart sample answer, points = 3 tips.",
    "softskills": "a career / soft-skill tip for students and freshers (LinkedIn, resume, cold email, communication, time management, handling rejection). answer_text = the tip in 1-2 lines, points = 3 action steps.",
}
GEN = """{rules}

DevDhaaba YouTube Short (35-50 seconds). Make {what}
Screen text in ENGLISH. Narration ("say") in Hinglish as per the rules: hook line first (a question that stops scrolling),
then the question, then "socho" pause line, then the answer and why, last line: "Follow karo, roz 2 aise sawaal."
Do NOT repeat these earlier topics: {used}
Reply with ONLY JSON: {{"topic": "3-6 words", "title": "on-screen hook, max 32 chars", "q": "English question (or the situation)",
 "code": "" or program, "lang": "java"/"python"/"javascript"/"", "options": [] or 4 options, "answer": index or -1,
 "answer_text": "", "wrong": "", "right": "", "points": ["max 3 short English points"],
 "say": [7-10 lines], "reveal": index of the say line where the answer is first spoken,
 "yt_title": "max 70 chars, catchy, English/Hinglish, no #", "tags": ["10 keywords"]}}"""
CHECK = """Answer this MCQ yourself. Q: {q}\n{code}\nOptions: {opts}\nReply ONLY JSON: {{"answer": index 0-3}}"""


def history() -> list[dict]:
    p = DOCS / "history.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []


def good(s: dict, cat: str) -> str | None:
    if not s.get("title") or not s.get("q") or len(s.get("say") or []) < 5:
        return "missing title/q/say"
    if cat in ("coding", "mcq"):
        if len(s.get("options") or []) != 4 or not isinstance(s.get("answer"), int) or not 0 <= s["answer"] <= 3:
            return "need 4 options and answer index"
    if cat == "coding":
        real = runcode.run(s.get("code", ""), s.get("lang", ""))
        if real is None or runcode.norm(s["options"][s["answer"]]) != real:
            return f"real output {real!r} is not the marked option"
    if cat == "mcq":
        a = ask(CHECK.format(q=s["q"], code=s.get("code", ""), opts=" | ".join(f"{i}) {o}" for i, o in enumerate(s["options"]))), 500)
        if a.get("answer") != s["answer"]:
            return "second answer differs"
    if cat == "english" and not (s.get("wrong") and s.get("right")):
        return "need wrong and right"
    if cat in ("theory", "interview", "hr", "softskills") and not s.get("answer_text"):
        return "need answer_text"
    return None


def make(cat: str) -> dict:
    used = "; ".join(h["topic"] for h in history() if h["cat"] == cat)[-2500:] or "none"
    for attempt in range(4):
        s = ask(GEN.format(rules=VOICE_RULES, what=ASK[cat], used=used), 5000)
        err = good(s, cat)
        if err is None:
            s["cat"] = cat
            return s
        log.warning("%s try %d: %s", cat, attempt + 1, err)
    raise RuntimeError(f"no good {cat} short")


# ---------- vertical frames ----------

def bg() -> Image.Image:
    img = Image.new("RGB", (SW, SH), BG1)
    d = ImageDraw.Draw(img)
    for y in range(0, SH, 4):
        t = y / SH
        d.rectangle([0, y, SW, y + 4], fill=tuple(int(BG1[i] + (BG2[i] - BG1[i]) * t) for i in range(3)))
    return img


def fit(d, text, name, size, width, max_lines, min_size=26):
    while True:
        f = font(name, size)
        ls = wrap(d, text, f, width)
        if len(ls) <= max_lines or size <= min_size:
            return f, ls[:max_lines]
        size -= 2


def text_block(d, text, y, name="Montserrat-Bold.ttf", size=52, fill=CREAM, max_lines=6, x=80, width=SW - 160, center=False):
    f, ls = fit(d, text, name, size, width, max_lines)
    for ln in ls:
        lx = x + (width - d.textlength(ln, font=f)) / 2 if center else x
        d.text((lx, y), ln, font=f, fill=fill)
        y += f.size + 14
    return y


def frame(s: dict, k: int, sub: str, progress: float) -> Image.Image:
    img = bg()
    d = ImageDraw.Draw(img)
    label, col = CAT[s["cat"]]
    d.rounded_rectangle([60, 70, 450, 150], 22, fill=SAFFRON)
    d.text((88, 82), "DevDhaaba", font=font("Montserrat-ExtraBold.ttf", 54), fill=(25, 18, 12))
    lw = d.textlength(label, font=font("Montserrat-Bold.ttf", 36))
    d.rounded_rectangle([SW - 100 - lw, 82, SW - 60, 140], 18, fill=col)
    d.text((SW - 80 - lw, 90), label, font=font("Montserrat-Bold.ttf", 36), fill=(18, 14, 10))
    y = text_block(d, s["title"], 210, "Montserrat-ExtraBold.ttf", 78, CREAM, 3, center=True) + 30
    shown = k >= int(s.get("reveal") or 3)
    y = text_block(d, s["q"], y, size=46, fill=(230, 222, 210), max_lines=5) + 24
    if s.get("code"):
        lines = _tokens(s["code"].rstrip("\n"), {"javascript": "js"}.get(s.get("lang"), s.get("lang") or "text"))
        fs = 34 if len(lines) <= 7 else 28
        mf = font("CascadiaMono.ttf", fs)
        h = len(lines) * (fs + 12) + 40
        d.rounded_rectangle([60, y, SW - 60, y + h], 24, fill=(22, 22, 30), outline=(60, 60, 78), width=2)
        for i, ln in enumerate(lines):
            cx = 90
            for t, c in ln:
                d.text((cx, y + 20 + i * (fs + 12)), t, font=mf, fill=c)
                cx += d.textlength(t, font=mf)
        y += h + 30
    if s.get("options"):
        for i, o in enumerate(s["options"]):
            right = i == s.get("answer")
            fill, out = ((16, 60, 40), GREEN) if shown and right else ((32, 26, 22), (70, 60, 52))
            d.rounded_rectangle([60, y, SW - 60, y + 104], 22, fill=fill, outline=out, width=4 if shown and right else 2)
            d.text((90, y + 22), "ABCD"[i], font=font("Montserrat-ExtraBold.ttf", 50), fill=GREEN if shown and right else SAFFRON)
            f, ls = fit(d, str(o), "Montserrat-Bold.ttf", 42, SW - 260, 1, 26)
            d.text((170, y + 28), ls[0], font=f, fill=CREAM if not shown or right else MUTED)
            y += 122
    elif s["cat"] == "english":
        d.rounded_rectangle([60, y, SW - 60, y + 220], 24, fill=(60, 20, 24), outline=(248, 113, 113), width=3)
        d.text((90, y + 18), "WRONG", font=font("Montserrat-Bold.ttf", 34), fill=(248, 113, 113))
        text_block(d, s["wrong"], y + 70, size=44, max_lines=3, x=90, width=SW - 180)
        y += 250
        if shown:
            d.rounded_rectangle([60, y, SW - 60, y + 220], 24, fill=(16, 60, 40), outline=GREEN, width=3)
            d.text((90, y + 18), "RIGHT", font=font("Montserrat-Bold.ttf", 34), fill=GREEN)
            text_block(d, s["right"], y + 70, size=44, max_lines=3, x=90, width=SW - 180)
            y += 250
    elif shown and s.get("answer_text"):
        y = text_block(d, s["answer_text"], y, size=44, fill=GREEN, max_lines=6) + 20
    if shown:
        for p in (s.get("points") or [])[:3]:
            if y > SH - 520:
                break
            d.ellipse([70, y + 12, 98, y + 40], fill=CHAI)
            y = text_block(d, str(p), y, size=40, max_lines=2, x=120, width=SW - 200) + 12
    if k == int(s.get("reveal") or 3) - 1:
        d.ellipse([SW / 2 - 110, SH - 640, SW / 2 + 110, SH - 420], fill=SAFFRON)
        f = font("Montserrat-ExtraBold.ttf", 60)
        d.text((SW / 2 - d.textlength("SOCHO", font=f) / 2, SH - 565), "SOCHO", font=f, fill=(18, 14, 10))
    if sub:
        sf = font("Montserrat-Bold.ttf", 46)
        ls = wrap(d, sub, sf, SW - 160)[:3]
        top = SH - 330
        d.rounded_rectangle([50, top - 20, SW - 50, top + 62 * len(ls) + 10], 24, fill=(10, 8, 7))
        for i, ln in enumerate(ls):
            d.text(((SW - d.textlength(ln, font=sf)) / 2, top + i * 62), ln, font=sf, fill=CREAM)
    d.rectangle([0, SH - 14, int(SW * progress), SH], fill=SAFFRON)
    return img


def render(s: dict, out: Path) -> float:
    from . import voice
    work = out / "work"
    work.mkdir(parents=True, exist_ok=True)
    scene = {"type": "short", "say": say(s["say"])[:11]}
    audio, tm = voice.speak([scene], work / "tts", rate="+22%")
    voice.write_wav(work / "voice.wav", audio)
    ts, total, entries = tm[0], tm[0][-1], []
    for k in range(len(scene["say"])):
        p = work / f"f{k:03d}.png"
        frame(s, k, scene["say"][k]["en"], ts[k + 1] / total).save(p, compress_level=1)
        entries.append((p, ts[k + 1] - ts[k] if k else ts[1]))
    with (work / "list.txt").open("w", encoding="utf-8") as fh:
        for p, dur in entries:
            fh.write(f"file '{p.resolve().as_posix()}'\nduration {dur:.3f}\n")
        fh.write(f"file '{entries[-1][0].resolve().as_posix()}'\n")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(work / "list.txt"), "-i", str(work / "voice.wav"),
                    "-vf", "fps=30,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-tune", "stillimage", "-crf", "20",
                    "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", str(out / "video.mp4")], check=True)
    return total


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s: %(message)s")
    ap = argparse.ArgumentParser()
    ap.add_argument("--slot", choices=list(SLOTS))
    ap.add_argument("--n", type=int)
    a = ap.parse_args()
    DOCS.mkdir(parents=True, exist_ok=True)
    sp = DOCS / "state.json"
    st = json.loads(sp.read_text()) if sp.exists() else {}
    now = dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=5, minutes=30)
    today = now.date().isoformat()
    made = 0
    for slot in [a.slot] if a.slot else list(SLOTS):
        cfg = SLOTS[slot]
        mine = st.get(slot, {"next": 1})
        if not a.n and mine.get("built") == today:
            continue
        n = a.n or mine["next"]
        cat = cfg["cats"][(n - 1) % len(cfg["cats"])]
        s = make(cat)
        out = ROOT / "out" / cfg["track"]
        out.mkdir(parents=True, exist_ok=True)
        secs = render(s, out)
        if not 15 <= secs <= 175:
            raise SystemExit(f"quality gate: short is {secs:.0f} s")
        hh, mm = map(int, cfg["time"].split(":"))
        when = dt.datetime.combine(now.date(), dt.time(hh, mm))
        if when - dt.timedelta(minutes=90) < now.replace(tzinfo=None):
            when += dt.timedelta(days=1)  # too close: next day's slot
        title = re.sub(r"[#<>]", "", s.get("yt_title") or s["title"])[:88].strip() + " #shorts"
        desc = [s["q"], "", s.get("answer_text") or s.get("right") or "", "",
                "Roz 2 Shorts + roz 3 Story Coding sawaal (Java, Python, C++) + har Ravivar 60 MCQs.",
                "▶️ https://www.youtube.com/@DevDhaaba", "", f"Lesson code: {cfg['track']}-day{n:03d}", "",
                "#shorts #interview #coding #hindi #devdhaaba"]
        meta = {"track": cfg["track"], "day": n, "tag": f"{cfg['track']}-day{n:03d}", "title": title,
                "description": "\n".join(desc)[:4900], "tags": list(dict.fromkeys([*s.get("tags", [])[:12], "shorts", "devdhaaba"])),
                "publish_at": (when - dt.timedelta(hours=5, minutes=30)).strftime("%Y-%m-%dT%H:%M:00Z"), "short": True}
        (out / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
        hist = history() + [{"cat": cat, "topic": s.get("topic") or s["title"], "slot": slot, "n": n}]
        (DOCS / "history.json").write_text(json.dumps(hist, ensure_ascii=False, indent=1), encoding="utf-8")
        if not a.n:
            st[slot] = {"next": n + 1, "built": today}
            sp.write_text(json.dumps(st))
        made += 1
        log.info("short %s #%d (%s): %s, %.0f s, publish %s", slot, n, cat, s["title"], secs, meta["publish_at"])
    if not made:
        raise SystemExit(3)


if __name__ == "__main__":
    main()
