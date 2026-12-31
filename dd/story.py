"""Story Coding track: one video a day with 3 story-style coding problems (easy, medium, hard).

For each problem the free AI writes an ORIGINAL story, a brute-force and an optimal Python solution,
a random-input generator and a dry-run tracer. Then it ports the solution to Java and C++.
Nothing reaches the video until all four programs agree on 40+ random inputs and the examples
(brute force = the judge). A failing problem goes back to the AI with the error; if it still fails,
the next idea is used. The video then teaches: story -> input/output -> hand dry run (states come
from really running the tracer) -> brute force -> optimal idea -> pseudocode -> Java, Python and C++
line by line -> complexity -> speed trick. The hook at the start teases the 3 tricks.

python -m dd.story                # next day (docs/story/state.json)
python -m dd.story --day 1        # (re)make day 1
python -m dd.story --day 1 --no-video
"""
import argparse
import datetime as dt
import json
import logging
import random
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from .plan import ROOT
from .writer import ask

log = logging.getLogger("story")
DOCS = ROOT / "docs" / "story"
BANK = ROOT / "syllabus" / "story_bank.txt"
LEVELS = {"E": "EASY", "M": "MEDIUM", "H": "HARD"}
LANGS = [("java", "Java"), ("python", "Python"), ("cpp", "C++")]
TRACK = {"name": "Story Coding Questions", "prefix": "Story Coding Day",
         "playlist": "Story Coding Questions (Hindi) | Java, Python, C++ | Interview Logic Building | DevDhaaba",
         "playlist_desc": "Roz 3 naye story-wale coding sawaal (Easy, Medium, Hard): story ko todna, haath se dry run, brute force, "
                          "optimal logic, phir Java, Python aur C++ mein har line samjhakar code, complexity aur speed trick. "
                          "Coding round, online assessment aur interview ke liye logic building, Hinglish mein.",
         "keywords": ["coding interview questions hindi", "dsa in hindi", "leetcode in hindi", "logic building",
                      "java python c++ coding", "online assessment questions", "coding round preparation"]}
START = "2026-12-31"  # day 1 goes live on this date (IST)
BUFFER = 2
STRICT = bool(shutil.which("g++"))  # CI has g++; a laptop without it checks Java + Python only

VOICE_RULES = """Har "say" line ek object: {"hi": "...", "en": "..."}
- "hi" = bolne ke liye: Hindi DEVANAGARI, technical words English letters mein (array, HashMap, loop, index...).
- "en" = screen caption: wahi line Roman Hinglish mein.
Example: {"hi": "अब हम हर element को एक-एक करके देखेंगे।", "en": "Ab hum har element ko ek-ek karke dekhenge."}
Har line 8-20 words, bolne jaisi natural. Ek PROFESSIONAL teacher jaise, ekdam simple, jaise fresher ko samjha rahe ho jise
ye sawaal pehli baar dikha hai. Faltu filler nahi ("doston", "subscribe", mazak nahi)."""

PROB = """You are a coding-interview problem setter. Write ONE ORIGINAL problem in clear professional ENGLISH, in the
exact style of a LeetCode / company online-assessment problem: a short real-world story (3-6 sentences) that hides the
real task, then a precise statement. Do NOT copy any LeetCode/HackerRank/GFG statement: new story, new wording.
Story setting: {setting}. Level: {level}. Pattern: {pattern}. Core task: {task}.
Input comes from stdin, output goes to stdout, simple format (e.g. first line N, second line N space-separated integers).

Reply with ONLY JSON:
{{"name": "English title like a LeetCode problem, max 40 chars",
 "story": "English: the story + the precise statement of what to compute",
 "task": "English, 1 line: the real task in plain words",
 "input_format": ["Line 1: ...", "Line 2: ..."],
 "output_format": "English",
 "constraints": ["1 <= N <= 10^5", "..."],
 "examples": [{{"input": "5\\n1 6 2 3 4\\n", "output": "2", "why": "English explanation, 1-2 lines"}}, {{"input": "...", "output": "...", "why": "..."}}],
 "brute_py": "complete Python 3 program (stdin -> stdout): the simplest possible method, may be slow but 100% correct",
 "py": "complete Python 3 program, OPTIMAL: def solve(...) + input reading and print below. Clear variable names, max 30 lines, no comments",
 "gen_py": "Python code with def gen(rng): returns ONE random valid input string (newlines included) with SMALL sizes (N <= 8, small values) so brute force is fast; sometimes edge cases (N=1, all equal, answer -1/0)",
 "trace_py": "Python code with def trace(inp): runs the OPTIMAL idea on the input string and returns a list of 4-12 states for a visual dry run. State keys: arr (list of values/chars, optional), grid (list of lists, optional), hl (list of highlighted indices in arr), ptr (dict pointer name -> index in arr), vars (dict, max 4 short items), aux (optional dict {{name: 'stack'/'map'/'heap'/'set', items: [short strings]}}), note (max 60 chars, simple Roman Hinglish: is step mein kya hua). The last state shows the final answer.",
 "complexity": {{"brute": "O(n^2) time, O(1) space", "optimal": "O(n) time, O(n) space"}},
 "trick": {{"title": "max 6 words, Roman Hinglish/English", "signal": "Roman Hinglish: sawaal mein kaunse words/hint dikhe to yahi pattern (1 line)", "steps": ["3-4 short Roman Hinglish steps: test mein jaldi kaise solve karein"]}},
 "tags": ["pattern keywords"]}}"""

PORT = """Ye Python solution test se pass ho chuka hai:
```python
{py}
```
Input format: {fmt}
Bilkul yahi logic, yahi input/output Java aur C++ mein likho, beginner ke liye saaf code:
- Java: import java.util.*; public class Main; input Scanner sc = new Scanner(System.in); main + ek static solve method;
  max 35 lines, comments nahi, package nahi. Bada sum ho sakta hai to long.
- C++: #include <bits/stdc++.h>; using namespace std; cin/cout; ek solve function; max 35 lines, comments nahi; long long jahan zaroori.
Reply with ONLY JSON: {{"java": "...", "cpp": "..."}}"""

FIX = """Ye coding sawaal aur uske programs test mein FAIL hue:
{err}
Sawaal: {task}. Input format: {fmt}
Programs (JSON): {code}
Galti dhoondh ke theek karo. Wahi keys wapas do (sirf jo badla woh bhi chalega), ONLY JSON."""

TEACH = """{rules}

Sawaal ({level}, pattern: {pattern}): "{name}" (screen par English mein likha hai, tum Hinglish mein samjhao)
Problem (English): {story}
Asli kaam: {task}
Input: {fmt}. Output: {out}. Constraints: {cons}
Example 1: input {ex_in!r} -> output {ex_out!r} ({why})
Brute force: {brute_c}. Optimal: {opt_c}.
Optimal Python code:
```python
{py}
```
Dry run ke {k} steps (ye states asli code chala ke nikle hain):
{steps}
Trick: {trick}

Is sawaal ka "samjhana" wala hissa likho. Reply with ONLY JSON:
{{"story_say": [6-10 lines: screen par likhe English problem ko Hinglish mein simple karke samjhao, mushkil English words ka matlab bhi batao, phir saaf bolo ki asal mein kya poocha hai],
 "breakdown": {{"bullets": ["Input: ...", "Output: ...", "Asli sawaal: ...", "Constraint hint: ..."], "say": [5-8 lines: input/output kaise padhein, constraints se kya pata chalta hai (n bada hai to O(n^2) nahi chalega)]}},
 "manual_say": [[1-3 lines] for EACH of the {k} dry-run steps, in order: insaan haath se kaise karega, kya dekha, kya badla],
 "brute": {{"bullets": ["2-4 short bullets"], "say": [5-7 lines: seedha tareeka kya hai, kyun sahi hai, kyun slow hai]}},
 "idea": {{"steps": ["3-6 boxes, max 4 words each"], "say": [6-10 lines: optimal soch kaise aayi, step by step logic build karo]}},
 "pseudo": {{"code": "pseudocode, max 12 lines, simple English", "say": [5-8 lines]}},
 "complexity_say": [3-5 lines: brute vs optimal time/space, simple shabdon mein],
 "trick_say": [4-6 lines: ye trick, kaunsa signal dikhe to turant ye pattern, test mein speed se kaise likhein]}}"""

CODE = """{rules}

Sawaal: "{name}" ({task}). Pattern: {pattern}.
Ye {lang} code hai (line numbers ke saath):
{numbered}

Is call mein SIRF lines {a}-{b} ko LINE BY LINE samjhao (baaki code sirf context ke liye hai), jaise fresher ko jo syntax bhi
bhool gaya ho: har line kya karti hai, har keyword/method kyun (jaise import kya laata hai, Scanner/cin kya karta hai, loop kaise
chalta hai, data structure kyun chuna). Lines {a}-{b} mein koi line skip nahi. Khaali lines aur akele brackets ko saath wali line ke saath jodo.
Reply with ONLY JSON:
{{"segments": [{{"lines": [start, end], "say": [1-3 lines]}}, ...]  (1-3 lines per segment, in order, lines {a}-{b} covered),
 "internals": {internals}}}"""

INTERNALS = """{{"title": "{lang} mein <data structure> andar se", "bullets": ["3-5 short bullets"],
   "say": [5-8 lines: is code mein jo main data structure / library use hua woh backend mein kaise kaam karta hai (jaise HashMap: hashing, bucket, O(1) average) aur yahi kyun chuna]}}"""

HOOK = """{rules}

Aaj DevDhaaba "Story Coding" Day {day} ke 3 sawaal:
{items}
Reply with ONLY JSON:
{{"hook_say": [6-9 lines: video ki shuruaat. Pehli line hi strong hook (jaise coding round mein story padh ke dimaag blank ho jaata hai?).
   Phir teeno sawaal aur unki speed tricks ki jhalak, aur bolo ki end tak dekhoge to aise kisi bhi story sawaal ko todna aa jayega],
 "outro_say": [4-6 lines: teeno tricks ka recap, kal 3 naye sawaal, khud bina dekhe code likhne ko bolo],
 "yt_title": "max 70 chars, keyword pehle, jaise 'Coding Interview Story Questions: Prefix Sum, Stack, DP (Hindi)'",
 "yt_hook": "description ki pehli 2 lines, keyword-rich Roman Hinglish, max 220 chars",
 "yt_learn": ["5-7 bullets"],
 "yt_tags": ["15 search keywords: English + Hinglish"],
 "thumb_title": "max 5 words, jaise 'Story Questions Tod Do'"}}"""


WORK: dict = {"dir": None}


def cached(key: str, fn):
    """Each finished AI step is saved (docs/story/work/dayNNN/), so a run that runs out of free quota
    resumes from there next time instead of starting again."""
    path = WORK["dir"] / f"{key}.json" if WORK["dir"] else None
    if path and path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    out = fn()
    if path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


def load_bank() -> list[tuple[str, str, str]]:
    rows = []
    for raw in BANK.read_text(encoding="utf-8").splitlines():
        if raw.strip() and not raw.startswith("#"):
            lv, pat, task = [p.strip() for p in raw.split("|", 2)]
            rows.append((lv, pat, task))
    return rows


def history() -> list[dict]:
    p = DOCS / "history.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else []


def ideas_for(day: int) -> list[tuple[str, str, str]]:
    bank, seen = load_bank(), {(h["pattern"].lower(), h["task"].lower()) for h in history() if h["day"] != day}
    fresh = [b for b in bank if (b[1].lower(), b[2].lower()) not in seen]
    pick = []
    for lv in "EMH":
        mine = [b for b in bank[(day - 1) * 3: day * 3] if b[0] == lv and b in fresh]
        pick.append(mine[0] if mine else None)
    if all(pick):
        return pick
    used = "; ".join(f"{h['pattern']}: {h['task']}" for h in history()[-150:])
    new = ask(f"""Coding interview ke liye 3 NAYE problem ideas do: ek easy, ek medium, ek hard. Pehle use ho chuke (repeat NAHI):
{used}
Reply ONLY JSON: {{"ideas": [{{"level": "E", "pattern": "...", "task": "1 line core task"}}, {{"level": "M", ...}}, {{"level": "H", ...}}]}}""")
    got = {i["level"]: (i["level"], i["pattern"], i["task"]) for i in new["ideas"]}
    return [p or got[lv] for p, lv in zip(pick, "EMH")]


# ---------- checking ----------

def _norm(s: str) -> str:
    return "\n".join(ln.rstrip() for ln in s.strip().splitlines())


def _run(cmd: list, inp: str, cwd: Path) -> str:
    r = subprocess.run(cmd, input=inp, capture_output=True, text=True, timeout=15, cwd=cwd)
    if r.returncode != 0:
        raise RuntimeError(f"{Path(cmd[-1]).name} crashed: {(r.stderr or r.stdout)[-600:]}")
    return _norm(r.stdout)


def check(p: dict) -> str | None:
    """None if brute, Python, Java (and C++) agree on examples + random inputs, else the error text."""
    work = Path(tempfile.mkdtemp(prefix="story_"))
    try:
        (work / "brute.py").write_text(p["brute_py"], encoding="utf-8")
        (work / "sol.py").write_text(p["py"], encoding="utf-8")
        (work / "Main.java").write_text(p["java"], encoding="utf-8")
        progs = {"python": [sys.executable, "sol.py"]}
        r = subprocess.run(["javac", "Main.java"], capture_output=True, text=True, cwd=work, timeout=120)
        if r.returncode:
            return "Java compile error: " + r.stderr[-800:]
        progs["java"] = ["java", "-cp", ".", "Main"]
        if STRICT:
            (work / "sol.cpp").write_text(p["cpp"], encoding="utf-8")
            r = subprocess.run(["g++", "-O2", "-std=c++17", "-o", "sol", "sol.cpp"], capture_output=True, text=True, cwd=work, timeout=120)
            if r.returncode:
                return "C++ compile error: " + r.stderr[-800:]
            progs["cpp"] = [str(work / "sol")]
        ns: dict = {}
        exec(p["gen_py"], ns)  # noqa: S102 - our own pipeline's generated helper, run in CI
        rng = random.Random(7)
        cases = [(ex["input"], _norm(str(ex["output"]))) for ex in p["examples"]] + [(ns["gen"](rng), None) for _ in range(40)]
        for inp, want in cases:
            inp = inp if inp.endswith("\n") else inp + "\n"
            judge = _run([sys.executable, "brute.py"], inp, work)
            if want is not None and judge != want:
                return f"Example galat: input {inp!r} ka brute force output {judge!r} hai, example mein {want!r} likha hai"
            for lang, cmd in progs.items():
                got = _run(cmd, inp, work)
                if got != judge:
                    return f"{lang} galat: input {inp!r} par output {got!r}, sahi (brute force) {judge!r}"
        ns = {}
        exec(p["trace_py"], ns)  # noqa: S102
        states = ns["trace"](p["examples"][0]["input"])
        if not isinstance(states, list) or not 2 <= len(states) <= 16 or not all(isinstance(s, dict) for s in states):
            return "trace() must return a list of 4-12 dict states"
        p["trace"] = [clean_state(s) for s in states[:12]]
        return None
    except subprocess.TimeoutExpired:
        return "Program too slow / infinite loop on a small input (timeout)"
    except Exception as exc:  # noqa: BLE001 - every failure goes back to the AI as text
        return f"{type(exc).__name__}: {str(exc)[:600]}"
    finally:
        shutil.rmtree(work, ignore_errors=True)


def clean_state(s: dict) -> dict:
    short = lambda v: str(v)[:14]
    out = {"note": str(s.get("note", ""))[:80]}
    if isinstance(s.get("arr"), (list, tuple)):
        out["arr"] = [short(v) for v in s["arr"][:16]]
    if isinstance(s.get("grid"), (list, tuple)):
        out["grid"] = [[short(v) for v in row[:10]] for row in s["grid"][:8] if isinstance(row, (list, tuple))]
    out["hl"] = [i for i in s.get("hl", []) if isinstance(i, int)] if isinstance(s.get("hl"), list) else []
    out["ptr"] = {str(k)[:8]: v for k, v in (s.get("ptr") or {}).items() if isinstance(v, int)} if isinstance(s.get("ptr"), dict) else {}
    out["vars"] = {str(k)[:12]: short(v) for k, v in list((s.get("vars") or {}).items())[:5]} if isinstance(s.get("vars"), dict) else {}
    aux = s.get("aux")
    if isinstance(aux, dict) and isinstance(aux.get("items"), (list, tuple)):
        out["aux"] = {"name": str(aux.get("name", ""))[:10], "items": [str(v)[:16] for v in aux["items"][:10]]}
    return out


SETTINGS = ["a railway station and train coaches", "a street cricket tournament", "a college tech fest", "a village fair",
            "a grocery shop's accounts", "a food delivery app", "school exam results", "a city bus depot", "wedding catering",
            "a mobile recharge shop", "a college library", "a farmer and the vegetable market", "a metro rail network",
            "a cricket player auction", "a hospital queue", "a mall parking lot", "a courier company", "a kite festival",
            "a hostel mess", "a delivery rider's route", "an online exam portal", "cinema hall seats", "a gym",
            "a tiffin delivery network", "an election booth", "bank ATMs", "a sweet shop during Diwali", "an e-commerce sale",
            "a coaching institute's test series", "a power grid"]


def make_problem(lv: str, pattern: str, task: str, setting: str = "an everyday Indian place") -> dict:
    for attempt in range(3):
        p = ask(PROB.format(level=LEVELS[lv], pattern=pattern, task=task, setting=setting), 9000)
        fmt = " / ".join(p.get("input_format", []))
        p.update(ask(PORT.format(py=p["py"], fmt=fmt), 6000))
        for fix in range(3):
            err = check(p)
            if err is None:
                p.update(level=lv, pattern=pattern, idea=task)
                log.info("verified %s: %s", LEVELS[lv], p["name"])
                return p
            log.warning("check failed (%d/%d): %s", attempt + 1, fix + 1, err[:300])
            code = json.dumps({k: p[k] for k in ("examples", "brute_py", "py", "java", "cpp", "gen_py", "trace_py")}, ensure_ascii=False)
            p.update(ask(FIX.format(err=err, task=p["task"], fmt=fmt, code=code), 9000))
    raise RuntimeError(f"could not verify a problem for: {pattern}")


# ---------- teaching scenes ----------

def say(lines) -> list[dict]:
    out = []
    for ln in lines or []:
        if isinstance(ln, str):
            ln = {"hi": ln, "en": ln}
        if isinstance(ln, dict) and str(ln.get("hi", "")).strip():
            out.append({"hi": ln["hi"].strip(), "en": str(ln.get("en") or ln["hi"]).strip()})
    return out or [{"hi": "चलो आगे बढ़ते हैं।", "en": "Chalo aage badhte hain."}]


def numbered(code: str) -> str:
    return "\n".join(f"{i:>2}| {ln}" for i, ln in enumerate(code.rstrip().splitlines(), 1))


def segments(raw: list, code: str) -> list[dict]:
    """Ordered, clamped segments that cover every non-blank line (gaps join the segment before)."""
    lines = code.rstrip().splitlines()
    n, segs = len(lines), []
    for s in raw or []:
        try:
            a, b = int(s["lines"][0]), int(s["lines"][-1])
        except Exception:  # noqa: BLE001
            continue
        a, b = max(1, min(a, n)), max(1, min(b, n))
        if b >= a and (not segs or a > segs[-1]["lines"][1]):
            if segs and a > segs[-1]["lines"][1] + 1:
                gap = [i for i in range(segs[-1]["lines"][1] + 1, a) if lines[i - 1].strip()]
                if gap:
                    segs[-1]["lines"][1] = a - 1
            segs.append({"lines": [a, b], "say": say(s.get("say"))})
    if not segs:
        raise ValueError("no code segments")
    segs[0]["lines"][0] = 1
    segs[-1]["lines"][1] = n
    return segs


def explain(p: dict, qi: int, lang: str, label: str, code: str) -> dict:
    """Line-by-line narration, asked 10 lines at a time: one big answer for a 30-line program
    overflows the free model's output (cut-off JSON)."""
    old = WORK["dir"] / f"q{qi}_{lang}.json" if WORK["dir"] else None
    if old and old.exists():
        return json.loads(old.read_text(encoding="utf-8"))
    n = len(code.rstrip().splitlines())
    segs, inside = [], {}
    for a in range(1, n + 1, 10):
        b = min(n, a + 9)
        last = b == n
        part = cached(f"q{qi}_{lang}_{a:02d}", lambda a=a, b=b, last=last: ask(CODE.format(
            rules=VOICE_RULES, name=p["name"], task=p["task"], pattern=p["pattern"], lang=label, numbered=numbered(code),
            a=a, b=b, internals=INTERNALS.format(lang=label) if last else "{}"), 6000))
        segs += [sg for sg in part.get("segments") or [] if isinstance(sg, dict)]
        inside = part.get("internals") or inside
    return {"segments": segs, "internals": inside}


def teach(p: dict, qi: int) -> tuple[list[dict], list[tuple[int, str]]]:
    ex = p["examples"][0]
    steps = "\n".join(f"{k + 1}. {json.dumps(s, ensure_ascii=False)}" for k, s in enumerate(p["trace"]))
    t = cached(f"q{qi}_teach", lambda: ask(TEACH.format(rules=VOICE_RULES, level=LEVELS[p["level"]], pattern=p["pattern"], name=p["name"], story=p["story"],
                         task=p["task"], fmt=" / ".join(p["input_format"]), out=p["output_format"], cons=", ".join(p["constraints"]),
                         ex_in=ex["input"], ex_out=ex["output"], why=ex.get("why", ""), brute_c=p["complexity"]["brute"],
                         opt_c=p["complexity"]["optimal"], py=p["py"], k=len(p["trace"]), steps=steps,
                         trick=json.dumps(p["trick"], ensure_ascii=False)), 9000))
    lvl, tag = LEVELS[p["level"]], f"Q{qi}"
    sc, ch = [], []
    ch.append((0, f"Q{qi} {lvl}: {p['name']}"))
    sc.append({"type": "title", "kicker": f"SAWAAL {qi} / 3  •  {lvl}  •  {p['pattern'][:30].upper()}", "title": p["name"],
               "bullets": [p["pattern"][:34], p["complexity"]["optimal"][:34]],
               "say": [{"hi": f"सवाल नंबर {qi}, level {lvl.lower()}। नाम है: {p['name']}।", "en": f"Sawaal number {qi}, level {lvl.lower()}: {p['name']}."},
                       {"hi": "पहले story समझेंगे, फिर हाथ से solve करेंगे, फिर तीनों languages में code।",
                        "en": "Pehle story samjhenge, phir haath se solve karenge, phir teeno languages mein code."}]})
    sc.append({"type": "problem", "title": p["name"], "story": p["story"], "examples": p["examples"][:2], "say": say(t["story_say"])})
    t = {k: (v if v else {}) for k, v in t.items()} if isinstance(t, dict) else {}
    b = t.get("breakdown") or {}
    for k in ("brute", "idea", "pseudo"):
        t[k] = t.get(k) if isinstance(t.get(k), dict) else {}
    sc.append({"type": "bullets", "title": "Sawaal ko todo: Input / Output", "bullets": [str(x)[:60] for x in (b.get("bullets") or [p["task"]])[:5]], "say": say(b.get("say"))})
    ch.append((len(sc), f"Q{qi}: haath se dry run"))
    ms = t.get("manual_say") or []
    for k, st in enumerate(p["trace"]):
        sc.append({"type": "trace", "title": f"Dry run: step {k + 1} / {len(p['trace'])}", "state": st,
                   "input": ex["input"].strip(), "say": say(ms[k] if k < len(ms) else [st["note"]])})
    sc.append({"type": "bullets", "title": f"Brute force ({p['complexity']['brute'][:24]})", "bullets": [str(x)[:60] for x in (t["brute"].get("bullets") or ["Har possibility check karo"])[:4]],
               "say": say(t["brute"].get("say"))})
    ch.append((len(sc), f"Q{qi}: optimal logic"))
    sc.append({"type": "flow", "title": "Optimal soch, step by step", "steps": [str(x)[:28] for x in (t["idea"].get("steps") or ["Input padho", "Logic lagao", "Answer print"])[:6]],
               "say": say(t["idea"].get("say"))})
    sc.append({"type": "code", "title": "Pseudocode", "lang": "text", "code": str(t["pseudo"].get("code") or p["task"]), "say": say(t["pseudo"].get("say"))})
    for lang, label in LANGS:
        code = p["py"] if lang == "python" else p[lang]
        c = explain(p, qi, lang, label, code)
        ch.append((len(sc), f"Q{qi}: {label} code"))
        for sg in segments(c.get("segments"), code):
            sc.append({"type": "explain", "title": f"{label} code, line by line", "lang": lang, "code": code,
                       "focus": sg["lines"], "say": sg["say"]})
        it = c.get("internals") or {}
        if it.get("bullets"):
            sc.append({"type": "bullets", "title": str(it.get("title", f"{label}: andar se kaise chalta hai"))[:48],
                       "bullets": [str(x)[:60] for x in it["bullets"][:5]], "say": say(it.get("say"))})
    ch.append((len(sc), f"Q{qi}: complexity + trick"))
    sc.append({"type": "compare", "title": "Time aur space", "left": {"head": "Brute force", "items": [p["complexity"]["brute"]]},
               "right": {"head": "Optimal", "items": [p["complexity"]["optimal"]]}, "say": say(t.get("complexity_say"))})
    sc.append({"type": "trick", "title": p["trick"]["title"], "signal": p["trick"]["signal"], "steps": p["trick"]["steps"][:4],
               "level": lvl, "say": say(t.get("trick_say"))})
    for s in sc:
        s["chapter"] = f"{tag} • {lvl}"
    return sc, ch


def build(day: int) -> dict:
    WORK["dir"] = DOCS / "work" / f"day{day:03d}"
    ideas = cached("ideas", lambda: ideas_for(day))
    places = random.Random(day).sample(SETTINGS, 3)  # 3 different worlds a day, so stories never feel the same
    probs = [cached(f"q{i}_problem", lambda lv=lv, pt=pt, tk=tk, pl=pl: make_problem(lv, pt, tk, pl))
             for i, ((lv, pt, tk), pl) in enumerate(zip(ideas, places), 1)]
    items = "\n".join(f"{i}. {LEVELS[p['level']]}: {p['name']} ({p['pattern']}). Trick: {p['trick']['title']}: {p['trick']['signal']}"
                      for i, p in enumerate(probs, 1))
    h = cached("hook", lambda: ask(HOOK.format(rules=VOICE_RULES, day=day, items=items), 5000))
    cards = [{"level": LEVELS[p["level"]], "name": p["name"], "trick": p["trick"]["title"]} for p in probs]
    scenes = [{"type": "hook", "title": f"Day {day}: 3 story sawaal, 3 speed tricks", "cards": cards, "chapter": "Hook", "say": say(h.get("hook_say"))}]
    chapters = [(0, "Aaj ke 3 sawaal + tricks")]
    for qi, p in enumerate(probs, 1):
        sc, ch = teach(p, qi)
        chapters += [(len(scenes) + i, name) for i, name in ch]
        scenes += sc
    chapters.append((len(scenes), "Recap: teeno tricks"))
    scenes.append({"type": "hook", "title": "Recap: aaj ki 3 tricks", "cards": cards, "reveal": True, "chapter": "Recap", "say": say(h.get("outro_say"))})
    return {"day": day, "problems": probs, "hook": h, "scenes": scenes, "chapters": chapters}


def seo(data: dict, timings: list) -> dict:
    from .daily import stamp
    n, h, probs = data["day"], data["hook"], data["problems"]
    title = f"{TRACK['prefix']} {n}: {h.get('yt_title', 'Coding Interview Story Questions (Hindi)')}"
    if len(title) > 95:
        title = title[:95].rsplit(" ", 1)[0]
    lines = [h.get("yt_hook", ""), "", "🧩 Aaj ke 3 sawaal:"]
    lines += [f"{i}. [{LEVELS[p['level']]}] {p['name']} ({p['pattern']})" for i, p in enumerate(probs, 1)]
    lines += ["", "✅ Is video mein seekhoge:"] + [f"• {x}" for x in h.get("yt_learn", [])] + ["", "⏱️ Chapters"]
    lines += [f"{stamp(0 if i == 0 else timings[s][0])} {name}" for i, (s, name) in enumerate(data["chapters"])]
    lines += ["", "Har sawaal ka code Java, Python aur C++ mein, aur teeno 40+ test cases par chala ke check kiya gaya hai.",
              "Sawaal DevDhaaba ke apne (original) hain, famous patterns par based.",
              f"▶️ Poori playlist: https://www.youtube.com/@DevDhaaba/playlists", "",
              "Voice aur slides automation se bante hain (AI-assisted). Galti dikhe to comment karo.", "",
              f"Lesson code: story-day{n:03d}", "", "#coding #dsa #java #python #cpp #hindi #devdhaaba"]
    tags = list(dict.fromkeys([*h.get("yt_tags", []), *TRACK["keywords"], "devdhaaba", "hindi"]))
    while sum(len(t) + 3 for t in tags) > 480:
        tags.pop()
    return {"title": title, "description": "\n".join(lines)[:4900], "tags": tags}


def save_site(data: dict) -> None:
    (DOCS / "lessons").mkdir(parents=True, exist_ok=True)
    keep = ("name", "level", "pattern", "story", "task", "input_format", "output_format", "constraints", "examples",
            "py", "java", "cpp", "complexity", "trick", "trace")
    lesson = {"day": data["day"], "problems": [{k: p.get(k) for k in keep} for p in data["problems"]]}
    (DOCS / "lessons" / f"day{data['day']:03d}.json").write_text(json.dumps(lesson, ensure_ascii=False, indent=1), encoding="utf-8")
    hist = [h for h in history() if h["day"] != data["day"]]
    hist += [{"day": data["day"], "level": p["level"], "pattern": p["pattern"], "task": p["idea"], "name": p["name"]} for p in data["problems"]]
    (DOCS / "history.json").write_text(json.dumps(hist, ensure_ascii=False, indent=1), encoding="utf-8")


def target_day() -> int:
    today = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=5, minutes=30)).date()
    return max(1, (today - dt.date.fromisoformat(START)).days + 1) + BUFFER


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s: %(message)s")
    ap = argparse.ArgumentParser()
    ap.add_argument("--day", type=int)
    ap.add_argument("--no-video", action="store_true")
    a = ap.parse_args()
    sp = DOCS / "state.json"
    n = a.day or (json.loads(sp.read_text())["next"] if sp.exists() else 1)
    if a.day is None and n > target_day():
        log.info("story: %d days ready ahead, nothing to build", BUFFER)
        raise SystemExit(3)
    out = ROOT / "out" / "story"
    out.mkdir(parents=True, exist_ok=True)
    data = build(n)
    save_site(data)
    (out / "lesson.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    meta = {"track": "story", "day": n, "tag": f"story-day{n:03d}", "playlist": TRACK["playlist"], "playlist_desc": TRACK["playlist_desc"]}
    if not a.no_video:
        from . import render, render_story, voice  # noqa: F401 - render_story registers the slide types
        audio, timings = voice.speak(data["scenes"], out / "tts", seed=n)
        voice.write_wav(out / "voice.wav", audio)
        render.render(data["scenes"], timings, out / "voice.wav", out / "video.mp4", f"Story Coding  •  Day {n}", out / "frames")
        render.thumbnail(n, data["hook"].get("thumb_title") or "Story Coding Questions",
                         "  •  ".join(LEVELS[p["level"]].title() + ": " + p["pattern"].split("(")[0].strip()[:18] for p in data["problems"]),
                         out / "thumb.jpg", track="Java • Python • C++")
        meta.update(seo(data, timings), minutes=round(timings[-1][-1] / 60, 1))
        if meta["minutes"] < 15 or not (out / "video.mp4").exists() or (out / "video.mp4").stat().st_size < 20_000_000:
            raise SystemExit(f"quality gate: video too short/small ({meta['minutes']} min), not releasing")
    (out / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    if a.day is None:
        DOCS.mkdir(parents=True, exist_ok=True)
        sp.write_text(json.dumps({"next": n + 1}))
    log.info("done story day %d", n)


if __name__ == "__main__":
    main()
