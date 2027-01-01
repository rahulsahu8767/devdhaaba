"""Turns one day's outline into a full lesson: video scenes (Hindi narration) + website notes + quiz.

Free AI only: Gemini (if GEMINI_API_KEY is set, better Hindi) else Cloudflare Workers AI.
Each outline point is written by its own call, so a 30-40 minute lesson never hits the
output limit. A checker validates every scene and compiles Java snippets with javac;
a broken snippet goes back to the AI once with the compiler error.
"""
import json
import logging
import os
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

import requests

log = logging.getLogger("writer")
CF_MODELS = ["@cf/meta/llama-3.3-70b-instruct-fp8-fast", "@cf/meta/llama-4-scout-17b-16e-instruct",
             "@cf/mistralai/mistral-small-3.1-24b-instruct"]
# Each model has its own free daily quota, so a lesson that runs one dry moves to the next.
GEMINI_MODELS = ["gemini-2.5-flash", "gemini-flash-latest", "gemini-2.5-flash-lite", "gemini-flash-lite-latest",
                 "gemini-2.0-flash", "gemini-2.0-flash-lite", "gemma-3-27b-it"]
SPENT: set = set()  # models out of quota (or missing) for the rest of this run

STYLE = """Tum "DevDhaaba" YouTube channel ke teacher ho: ek senior Indian {who} jo ek fresher
(English mein kamzor) ko job-ready bana raha hai. Ek PROFESSIONAL teacher ki tarah padhao: har cheez detail mein,
step by step, kuch bhi skip nahi. Sirf course ki baat: koi mazak, koi faltu intro/outro, koi "doston", "chai",
"subscribe" waali filler line NAHI. Order: pehle "kyun" (real problem), phir "kya" (definition + diagram),
phir "kaise" (code / commands), phir common galti, phir interview mein kaise poocha jaata hai.
Har TOOL ke liye hands-on dikhao: install/setup command (Windows ke hisaab se, Linux bhi), chalane ka command,
aur terminal ka real output. Example real-life ho (UPI payment, Zomato order, IRCTC) par chhota.
Galat ya adhoori jaankari bilkul nahi: version pe depend kare to bolo. Library names/APIs sirf wahi jo sach mein exist karte hain."""

WHO = {"java": "Java backend developer", "ai": "AI engineer (Python, LLM apps, RAG, agents)"}
COURSE = {"java": "26 hafte ka Java Full-Stack + AI Developer roadmap", "ai": "17 hafte ka AI Engineer (Python) roadmap"}

SCENES = """{style}

Course: {course}. Aaj: Week {week} ({week_title}), Day {day}: "{title}".
{mode}
Is call mein sirf ye hissa padhao (hissa {i} of {n}): "{point}"
Pichle hisse ka last idea (repeat mat karna): {prev}

Video ke {scenes_n} scenes likho. Har scene ka type:
- "bullets": title + 2-5 chhote bullets (Roman Hinglish/English, max 7 words each)
- "code": title + "lang" (java/python/sql/bash/js/yaml/text) + "code" (max 18 lines, max 60 chars/line, sahi chalne wala,
  Java ho to poori compile hone wali class; bash ho to commands + "output" mein terminal output) + optional "output" (program ka exact output)
- "flow": title + "steps" (3-6 boxes, max 4 words each) jo ek process dikhate hain
- "compare": title + "left" {{"head","items":[...]}} + "right" {{"head","items":[...]}} (2-4 items each)
Har scene mein "say": 4-8 lines jo teacher bolega. Har line ek object: {{"hi": "...", "en": "..."}}
- "hi" = bolne ke liye: Hindi DEVANAGARI script, technical words English letters mein (JVM, class, compile...).
- "en" = screen caption: wahi line Roman Hinglish mein (English letters), jaise:
  {{"hi": "जब तुम javac चलाते हो, तो compiler code को bytecode में बदल देता है।", "en": "Jab tum javac chalate ho, to compiler code ko bytecode mein badal deta hai."}}
Har line 8-20 words, bolne jaisi natural, seedhi. Code scene mein code ko line by line samjhao.
Poore hisse mein total "hi" kam se kam {words} words.

Saath mein "notes": website ke liye isi hisse ke DETAILED notes, Markdown, Roman Hinglish (Devanagari nahi),
headings (###), bullets, code blocks (```{lang}), setup commands, ek "Common galti" aur ek "Interview mein" line.

Reply with ONLY JSON: {{"scenes": [...], "notes": "..."}}"""

WRAP = """{style}

Aaj ka lesson: Week {week}, Day {day}: "{title}". Covered: {points}.
Practice task: {practice}
Ab end ka hissa likho. Reply with ONLY JSON:
{{"recap": [3 scenes jaise pehle: type "bullets" ya "compare", har ek mein "say" 4-6 lines (same {{"hi","en"}} objects); aakhri
scene mein 1 line: kal ka topic "{tomorrow}", aur 1 line: practice task karo, doubt website pe poocho],
 "quiz": [5 MCQ: {{"q": "Roman Hinglish question", "options": ["a","b","c","d"], "answer": 0-3, "why": "1-2 line"}}],
 "interview": [3 interview questions with 2-3 line answers: {{"q": "...", "a": "..."}}],
 "practice": "practice task ko 3-5 steps mein samjhao, Roman Hinglish, markdown",
 "summary": "2 line Roman Hinglish summary",
 "yt_title": "YouTube SEO title, max 60 chars, WITHOUT day number: main search keyword pehle, phir Hinglish hook, e.g. 'JDK vs JRE vs JVM: Java Kaise Chalti Hai? (Hindi)'",
 "yt_hook": "description ki pehli 2 lines: keyword-rich, Roman Hinglish, batao is video mein kya seekhoge (max 220 chars)",
 "yt_learn": ["5-7 bullets: is video mein kya seekhoge (Roman Hinglish, chhote)"],
 "yt_tags": ["15 search keywords jo log YouTube par type karte hain: English + Hinglish, topic + 'in hindi' variants"]}}"""

MODE = {
    "lesson": "Ye ek concept lesson hai: theory + code + diagrams.",
    "dsa": "Ye DSA/Lab day hai: agar DSA hai to pattern samjhao, phir sawaal ko dry-run ke saath solve karo (brute force -> optimal, "
           "complexity bolo), code {lang} mein. Agar Lab hai to experiment step by step karke dikhao, real outputs ke saath.",
    "project": "Ye PROJECT BUILD day hai: is hafte ki skills se project bana rahe hain. Is hisse mein ye feature banao, "
               "step by step: file ka naam bolo, code likho, chala ke output dikhao. Code real project jaisa (packages, naming).",
}


def _close(s: str) -> str:
    """Repairs JSON that was cut off mid-way (small free models stop early): closes the open
    string, drops a dangling key or comma, then closes every open bracket."""
    stack, in_str, esc = [], False, False
    for ch in s:
        if in_str:
            esc = (ch == "\\") and not esc
            if ch == '"' and not esc:
                in_str = False
            elif ch != "\\":
                esc = False
        elif ch == '"':
            in_str = True
        elif ch in "{[":
            stack.append("}" if ch == "{" else "]")
        elif ch in "}]" and stack:
            stack.pop()
    if in_str:
        s = (s[:-1] if esc else s) + '"'  # a cut right after a backslash would escape the closing quote
    s = s.rstrip()
    while s and s[-1] in ",:":
        if s[-1] == ":":  # key without a value: drop the key too
            s = s[: s.rstrip(":").rstrip().rfind('"', 0, len(s.rstrip(":").rstrip()) - 1)].rstrip()
        else:
            s = s[:-1].rstrip()
    return s + "".join(reversed(stack))


def _json(text: str) -> dict:
    text = text.strip().strip("`")
    i = text.find("{")
    if i < 0:
        raise ValueError("no json")
    text = text[i:]
    try:  # strict=False: raw newlines/tabs inside strings are fine
        return json.JSONDecoder(strict=False).raw_decode(text)[0]
    except json.JSONDecodeError:
        out = json.loads(_close(text), strict=False)
        log.warning("AI reply was cut off; repaired the JSON")
        return out


def ask(prompt: str, max_tokens: int = 7000) -> dict:
    """Returns parsed JSON from the first provider that answers with valid JSON."""
    errors = []
    key = os.environ.get("GEMINI_API_KEY")
    for model in [m for m in GEMINI_MODELS if m not in SPENT] if key else []:
        cfg = {"temperature": 0.7, "maxOutputTokens": max_tokens + 4000}
        if not model.startswith("gemma"):
            cfg["responseMimeType"] = "application/json"  # gemma has no JSON mode; _json() still parses it
        for attempt in range(3):
            try:
                r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                                  params={"key": key}, timeout=300,
                                  json={"contents": [{"parts": [{"text": prompt}]}], "generationConfig": cfg})
                if r.status_code == 429 and ("PerDay" in r.text or "per day" in r.text.lower() or attempt == 2):
                    SPENT.add(model)
                    log.warning("%s: daily quota used up, next model", model)
                    break
                if r.status_code == 429:
                    time.sleep(35)  # per-minute limit
                    continue
                if r.status_code == 404:
                    SPENT.add(model)
                    break
                r.raise_for_status()
                return _json(r.json()["candidates"][0]["content"]["parts"][0]["text"])
            except Exception as exc:  # noqa: BLE001 - try again / next model
                errors.append(f"{model}: {type(exc).__name__}")
                time.sleep(3)
    acc, tok = os.environ.get("CLOUDFLARE_ACCOUNT_ID"), os.environ.get("CLOUDFLARE_API_TOKEN")
    for model in CF_MODELS if acc and tok else []:
        for attempt in range(2):
            try:
                r = requests.post(f"https://api.cloudflare.com/client/v4/accounts/{acc}/ai/run/{model}",
                                  headers={"Authorization": f"Bearer {tok}"}, timeout=300,
                                  json={"messages": [{"role": "user", "content": prompt}],
                                        "max_tokens": max_tokens, "temperature": 0.6})
                r.raise_for_status()
                out = r.json()["result"]["response"]
                return out if isinstance(out, dict) else _json(out)
            except Exception as exc:  # noqa: BLE001
                errors.append(f"{model}: {type(exc).__name__}")
                time.sleep(5)
    raise RuntimeError("AI failed: " + "; ".join(errors[-6:]))


def _ok_scene(s: dict) -> bool:
    t = s.get("type")
    if not isinstance(s.get("say"), list) or not s["say"] or not s.get("title"):
        return False
    s["say"] = [x for x in s["say"] if isinstance(x, str) or (isinstance(x, dict) and x.get("hi"))]
    if not s["say"]:
        return False
    if t == "bullets":
        return bool(s.get("bullets"))
    if t == "code":
        return bool(s.get("code"))
    if t == "flow":
        return len(s.get("steps") or []) >= 2
    if t == "compare":
        return bool(s.get("left", {}).get("items")) and bool(s.get("right", {}).get("items"))
    return False


def javac_error(code: str) -> str | None:
    """Compiles a self-contained Java snippet. Returns the error, or None if fine/not checkable."""
    if not shutil.which("javac") or "class " not in code or re.search(r"import\s+(org|jakarta|lombok)", code):
        return None
    m = re.search(r"public\s+(?:final\s+)?(?:class|record|interface|enum)\s+(\w+)", code)
    name = m.group(1) if m else "Main"
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / f"{name}.java").write_text(code, encoding="utf-8")
        r = subprocess.run(["javac", "-nowarn", f"{name}.java"], cwd=d, capture_output=True, text=True, timeout=60)
        return None if r.returncode == 0 else r.stderr[-800:]


def py_error(code: str) -> str | None:
    try:
        compile(code, "snippet.py", "exec")
        return None
    except SyntaxError as exc:
        return f"SyntaxError line {exc.lineno}: {exc.msg}"


def check(scenes: list[dict], prompt_base: str) -> list[dict]:
    good = [s for s in scenes if isinstance(s, dict) and _ok_scene(s)]
    for s in good:
        if s["type"] == "code" and s.get("lang") in ("java", "python"):
            err = javac_error(s["code"]) if s["lang"] == "java" else py_error(s["code"])
            if err:
                log.info("fixing java snippet: %s", err.splitlines()[0][:120])
                try:
                    fix = ask(f"Ye {s['lang']} code compile nahi hua.\nCODE:\n{s['code']}\nERROR:\n{err}\n"
                              'Sahi kiya hua code do (max 18 lines). Reply ONLY JSON: {"code": "...", "output": "..."}', 2500)
                    if fix.get("code") and not (javac_error if s["lang"] == "java" else py_error)(fix["code"]):
                        s["code"], s["output"] = fix["code"], fix.get("output", s.get("output", ""))
                    else:
                        s["type"], s["lang"] = "code", "text"  # still shown, but never claimed as runnable
                except Exception:  # noqa: BLE001
                    pass
        s["code"] = "\n".join(line[:70] for line in s.get("code", "").splitlines()[:22]) if s["type"] == "code" else ""
    return good


def write_day(day: dict, tomorrow: str) -> dict:
    n = len(day["points"])
    words = 700 if day["kind"] != "project" else 850
    sections, prev = [], "(ye pehla hissa hai, seedha topic se shuru karo, koi welcome nahi)"
    track = day.get("track", "java")
    lang = {"java": "java", "ai": "python"}[track]
    style = STYLE.format(who=WHO[track])
    mode = {k: v.format(lang=lang) for k, v in MODE.items()}
    for i, point in enumerate(day["points"], 1):
        prompt = SCENES.format(style=style, course=COURSE[track], lang=lang, week=day["week"], week_title=day["week_title"], day=day["day"],
                               title=day["title"], mode=mode[day["kind"]], i=i, n=n, point=point, prev=prev,
                               scenes_n="7-9", words=words)
        best = None  # (word count, section): the longest valid try is kept if none reaches the target
        for attempt in range(3):
            try:
                out = ask(prompt)
                scenes = check(out.get("scenes", []), prompt)
                count = sum(len(str(x.get("hi", x) if isinstance(x, dict) else x).split()) for s in scenes for x in s["say"])
                if scenes and (best is None or count > best[0]):
                    best = (count, {"point": point, "scenes": scenes, "notes": out.get("notes", "")})
                if count >= words * 0.5:
                    break
                log.warning("section %d short (%d words), retry", i, count)
            except Exception as exc:  # noqa: BLE001
                log.warning("section %d failed: %s", i, exc)
                time.sleep(10)
        if best is None:
            raise RuntimeError(f"section {i} could not be written")
        sections.append(best[1])
        prev = best[1]["scenes"][-1]["title"]
    wrap = ask(WRAP.format(style=style, week=day["week"], day=day["day"], title=day["title"],
                           points="; ".join(day["points"]), practice=day.get("practice", day.get("stack", "")),
                           tomorrow=tomorrow), 5000)
    return {"day": day, "sections": sections, "recap": check(wrap.get("recap", []), ""),
            "quiz": wrap.get("quiz", [])[:5], "interview": wrap.get("interview", [])[:3],
            "practice": wrap.get("practice", ""), "summary": wrap.get("summary", ""),
            "yt_title": wrap.get("yt_title") or day["title"], "yt_hook": wrap.get("yt_hook", ""),
            "yt_learn": wrap.get("yt_learn", [])[:7], "yt_tags": wrap.get("yt_tags", [])[:20]}
