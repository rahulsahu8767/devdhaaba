"""Extra slide types for the Story Coding track; importing this registers them in render.DRAW.

hook    3 cards (easy / medium / hard) with each problem's speed trick
problem the story on the left, example input/output on the right
trace   one dry-run state: array cells with pointers + highlights (or a grid), variables, a stack/map, the note
explain the whole program with the explained lines lit up (scrolls to them), Java / Python / C++ tabs
trick   the pattern signal and the fast steps, revealed with the voice
"""
import math

from PIL import ImageDraw

from . import render as R
from .render import BLUE, CHAI, CREAM, FT, GREEN, H, MUTED, SAFFRON, W, font, wrap

LVL_COL = {"EASY": GREEN, "MEDIUM": BLUE, "HARD": SAFFRON}
MONO = "CascadiaMono.ttf"


def _fit(d, text, name, size, width, max_lines, min_size=24):
    while True:
        f = font(name, size)
        lines = wrap(d, text, f, width)
        if len(lines) <= max_lines or size <= min_size:
            return f, lines[:max_lines]
        size -= 2


def draw_hook(img, s, k, p):
    d = ImageDraw.Draw(img)
    d.text((120, 130), s["title"], font=FT["title"], fill=CREAM)
    cards, n = s["cards"], len(s["say"])
    shown = len(cards) if s.get("reveal") else min(len(cards), max(1, math.ceil((k + 1) * len(cards) / max(1, n - 1))))
    cw, gap = (W - 240 - 2 * 50) / 3, 50
    for i, c in enumerate(cards):
        x, col = 120 + i * (cw + gap), LVL_COL.get(c["level"], SAFFRON)
        on = i < shown
        d.rounded_rectangle([x, 260, x + cw, 840], 30, fill=(32, 26, 22) if on else (22, 19, 17), outline=col if on else (50, 42, 36), width=5)
        d.rounded_rectangle([x + 30, 290, x + 30 + d.textlength(c["level"], font=FT["h2"]) + 40, 356], 18, fill=col if on else (50, 42, 36))
        d.text((x + 50, 296), c["level"], font=FT["h2"], fill=(18, 14, 10))
        if not on:
            continue
        f, lines = _fit(d, c["name"], "Montserrat-ExtraBold.ttf", 52, cw - 60, 3)
        y = 390
        for ln in lines:
            d.text((x + 30, y), ln, font=f, fill=CREAM)
            y += f.size + 12
        d.text((x + 30, 640), "SPEED TRICK", font=FT["small"], fill=col)
        f2, l2 = _fit(d, c["trick"], "Montserrat-Bold.ttf", 38, cw - 60, 3)
        for j, ln in enumerate(l2):
            d.text((x + 30, 680 + j * (f2.size + 8)), ln, font=f2, fill=CREAM)


def draw_problem(img, s, k, p):
    d = ImageDraw.Draw(img)
    d.text((120, 120), "PROBLEM", font=FT["small"], fill=SAFFRON)
    f, lines = _fit(d, s["title"], "Montserrat-ExtraBold.ttf", 56, 1050, 1)
    d.text((120, 156), lines[0], font=f, fill=CREAM)
    d.rounded_rectangle([120, 240, 1200, 860], 26, fill=(30, 24, 20), outline=CHAI, width=3)
    f, lines = _fit(d, s["story"], "Montserrat-Bold.ttf", 42, 1020, 13, 22)
    for i, ln in enumerate(lines):
        d.text((150, 268 + i * (f.size + 10)), ln, font=f, fill=CREAM)
    d.rounded_rectangle([1240, 240, W - 120, 860], 26, fill=(14, 16, 22), outline=BLUE, width=3)
    y = 266
    mono = font(MONO, 28)
    for j, ex in enumerate(s.get("examples", [])[:2]):
        d.text((1270, y), f"EXAMPLE {j + 1}  INPUT", font=FT["small"], fill=BLUE)
        y += 40
        for ln in ex["input"].strip().splitlines()[:4]:
            d.text((1270, y), ln[:30], font=mono, fill=CREAM)
            y += 36
        d.text((1270, y + 6), "OUTPUT", font=FT["small"], fill=GREEN)
        y += 44
        for ln in str(ex["output"]).strip().splitlines()[:3]:
            d.text((1270, y), ln[:30], font=mono, fill=(200, 255, 220))
            y += 36
        y += 30


def _cells(d, vals, hl, ptr, y, max_w=W - 240, x0=120):
    n = max(1, len(vals))
    cw = min(130, max_w / n)
    left = x0 + (max_w - cw * n) / 2
    vf = font("Montserrat-ExtraBold.ttf", int(min(52, cw * 0.42)))
    for i, v in enumerate(vals):
        x = left + i * cw
        on = i in hl
        d.rounded_rectangle([x + 4, y, x + cw - 4, y + cw - 8], 14, fill=(92, 58, 22) if on else (34, 28, 24),
                            outline=SAFFRON if on else (70, 60, 52), width=4 if on else 2)
        tw = d.textlength(v, font=vf)
        d.text((x + (cw - tw) / 2, y + (cw - 8 - vf.size) / 2 - 4), v, font=vf, fill=CREAM)
        iw = d.textlength(str(i), font=FT["small"])
        d.text((x + (cw - iw) / 2, y + cw + 2), str(i), font=FT["small"], fill=MUTED)
    stack = {}
    for name, idx in ptr.items():
        if 0 <= idx < len(vals):
            lvl = stack.get(idx, 0)
            stack[idx] = lvl + 1
            cx = left + idx * cw + cw / 2
            ty = y - 50 - lvl * 40
            tw = d.textlength(name, font=FT["small"])
            d.text((cx - tw / 2, ty - 6), name, font=FT["small"], fill=GREEN)
            if lvl == 0:
                d.polygon([(cx - 12, y - 18), (cx + 12, y - 18), (cx, y - 4)], fill=GREEN)
    return y + cw + 40


def draw_trace(img, s, k, p):
    d = ImageDraw.Draw(img)
    st = s["state"]
    d.text((120, 120), s["title"], font=FT["h2"], fill=CREAM)
    inp = " | ".join(s.get("input", "").splitlines())[:70]
    d.text((120, 178), f"Input: {inp}", font=font(MONO, 28), fill=MUTED)
    y = 330
    right_x = 120
    if st.get("grid"):
        g = st["grid"]
        rows, cols = len(g), max(len(r) for r in g)
        cs = min(86, 560 / max(rows, 1), 900 / max(cols, 1))
        gf = font("Montserrat-ExtraBold.ttf", int(cs * 0.4))
        for r, row in enumerate(g):
            for c, v in enumerate(row):
                x, yy = 120 + c * cs, 250 + r * cs
                d.rounded_rectangle([x + 3, yy + 3, x + cs - 3, yy + cs - 3], 10, fill=(34, 28, 24), outline=(70, 60, 52), width=2)
                tw = d.textlength(v, font=gf)
                d.text((x + (cs - tw) / 2, yy + (cs - gf.size) / 2 - 3), v, font=gf, fill=CREAM)
        right_x, y = 120 + cols * cs + 60, 250
    elif st.get("arr"):
        y = _cells(d, st["arr"], set(st.get("hl", [])), st.get("ptr", {}), 320)
    if right_x > 120:  # grid on the left: note, vars, aux in a right column
        f, lines = _fit(d, st.get("note", ""), "Montserrat-Bold.ttf", 40, W - 120 - right_x, 3)
        for i, ln in enumerate(lines):
            d.text((right_x, y + i * (f.size + 8)), ln, font=f, fill=GREEN)
        y += 170
        for name, val in st.get("vars", {}).items():
            d.text((right_x, y), f"{name} = {val}", font=font(MONO, 34), fill=CREAM)
            y += 50
        return
    f, lines = _fit(d, st.get("note", ""), "Montserrat-Bold.ttf", 44, W - 240, 2)
    for i, ln in enumerate(lines):
        d.text((120, y + i * (f.size + 8)), ln, font=f, fill=GREEN)
    y += 64 * len(lines) + 20
    x = 120
    vf = font(MONO, 34)
    for name, val in st.get("vars", {}).items():
        label = f"{name} = {val}"
        w = d.textlength(label, font=vf) + 50
        d.rounded_rectangle([x, y, x + w, y + 66], 16, fill=(20, 30, 46), outline=BLUE, width=3)
        d.text((x + 25, y + 13), label, font=vf, fill=CREAM)
        x += w + 24
    aux = st.get("aux")
    if aux:
        y += 96
        d.text((120, y + 14), f"{aux['name']}:", font=FT["h2"], fill=SAFFRON)
        x = 150 + d.textlength(f"{aux['name']}:", font=FT["h2"])
        af = font(MONO, 30)
        for it in aux["items"]:
            w = d.textlength(it, font=af) + 36
            if x + w > W - 120:
                break
            d.rounded_rectangle([x, y, x + w, y + 64], 14, fill=(46, 32, 20), outline=SAFFRON, width=2)
            d.text((x + 18, y + 14), it, font=af, fill=CREAM)
            x += w + 14


def _dim(c):
    return tuple(int(v * 0.38 + 18) for v in c)


def draw_explain(img, s, k, p):
    d = ImageDraw.Draw(img)
    x = 120
    for lang, label in (("java", "JAVA"), ("python", "PYTHON"), ("cpp", "C++")):
        w = d.textlength(label, font=FT["small"]) + 44
        on = lang == s["lang"]
        d.rounded_rectangle([x, 116, x + w, 166], 14, fill=SAFFRON if on else (40, 32, 26))
        d.text((x + 22, 124), label, font=FT["small"], fill=(20, 14, 8) if on else MUTED)
        x += w + 14
    d.text((x + 20, 122), s["title"], font=FT["small"], fill=CREAM)
    lines = R._tokens(s["code"].rstrip("\n"), s["lang"])
    n = len(lines)
    fs, lh = (32, 42) if n <= 15 else ((28, 36) if n <= 19 else (25, 31))
    fnt = font(MONO, fs)
    top, bottom = 200, 860
    vis = int((bottom - top - 30) // lh)
    a, b = s["focus"]
    start = 0 if n <= vis else max(0, min(n - vis, (a + b) // 2 - vis // 2 - 1))
    d.rounded_rectangle([120, top, W - 120, bottom], 22, fill=(22, 22, 30), outline=(60, 60, 78), width=2)
    y = top + 16
    for li in range(start, min(n, start + vis)):
        on = a <= li + 1 <= b
        if on:
            d.rectangle([124, y - 4, W - 124, y + lh - 6], fill=(60, 44, 22))
            d.rectangle([124, y - 4, 132, y + lh - 6], fill=SAFFRON)
        d.text((146, y), f"{li + 1:>2}", font=fnt, fill=SAFFRON if on else (80, 80, 100))
        cx = 146 + fnt.getlength("000")
        for text, col in lines[li]:
            d.text((cx, y), text, font=fnt, fill=col if on else _dim(col))
            cx += d.textlength(text, font=fnt)
        y += lh
    if start > 0:
        d.text((W - 330, top + 8), "upar aur lines", font=FT["small"], fill=MUTED)
    if start + vis < n:
        d.text((W - 400, bottom - 46), "neeche aur lines", font=FT["small"], fill=MUTED)


def draw_trick(img, s, k, p):
    d = ImageDraw.Draw(img)
    col = LVL_COL.get(s.get("level", ""), SAFFRON)
    tag = f"SPEED TRICK • {s.get('level', '')}"
    d.rounded_rectangle([120, 116, 172 + d.textlength(tag, font=FT["small"]), 176], 18, fill=col)
    d.text((146, 124), tag, font=FT["small"], fill=(18, 14, 10))
    f, lines = _fit(d, s["title"], "Montserrat-ExtraBold.ttf", 76, W - 240, 1)
    d.text((120, 196), lines[0], font=f, fill=CREAM)
    d.rounded_rectangle([120, 310, W - 120, 430], 20, fill=(20, 34, 28), outline=GREEN, width=3)
    d.text((150, 324), "SIGNAL", font=FT["small"], fill=GREEN)
    f, lines = _fit(d, s["signal"], "Montserrat-Bold.ttf", 38, W - 320, 2, 26)
    for i, ln in enumerate(lines):
        d.text((300, 326 + i * (f.size + 6)), ln, font=f, fill=CREAM)
    steps, n = s["steps"], len(s["say"])
    shown = min(len(steps), math.ceil((k + 1) * len(steps) / max(1, n)))
    y = 470
    for i, st in enumerate(steps[:shown]):
        d.ellipse([130, y + 10, 180, y + 60], fill=col)
        d.text((146, y + 14), str(i + 1), font=FT["small"], fill=(18, 14, 10))
        f, lines = _fit(d, st, "Montserrat-Bold.ttf", 40, W - 360, 2, 28)
        for j, ln in enumerate(lines):
            d.text((210, y + 8 + j * (f.size + 6)), ln, font=f, fill=CREAM)
        y += 100


def _pill(d, x, y, text, col, dark=True):
    w = d.textlength(text, font=FT["small"]) + 40
    d.rounded_rectangle([x, y, x + w, y + 50], 14, fill=col)
    d.text((x + 20, y + 8), text, font=FT["small"], fill=(18, 14, 10) if dark else CREAM)
    return x + w + 14


def draw_mcq(img, s, k, p):
    d = ImageDraw.Draw(img)
    lvl = str(s.get("level", "")).upper()
    x = _pill(d, 120, 116, f"Q {s['no']} / {s['total']}", SAFFRON)
    x = _pill(d, x, 116, s["area"][:34], (52, 44, 38), dark=False)
    if lvl:
        _pill(d, x, 116, lvl, LVL_COL.get(lvl, CHAI))
    f, lines = _fit(d, s["q"], "Montserrat-Bold.ttf", 46, W - 240, 3, 28)
    for i, ln in enumerate(lines):
        d.text((120, 190 + i * (f.size + 10)), ln, font=f, fill=CREAM)
    top = 200 + len(lines) * (f.size + 10) + 20
    shown, think = k >= s["reveal"], k == s["reveal"] - 1
    if s.get("code"):
        code_lines = R._tokens(s["code"].rstrip("\n"), {"javascript": "js"}.get(s.get("lang"), s.get("lang") or "text"))
        fs = 30 if len(code_lines) <= 10 else 24
        lh = fs + 10
        mf = font(MONO, fs)
        d.rounded_rectangle([120, top, 1080, 860], 20, fill=(22, 22, 30), outline=(60, 60, 78), width=2)
        for li, ln in enumerate(code_lines[: int((860 - top - 30) // lh)]):
            cx = 146
            for text, col in ln:
                d.text((cx, top + 18 + li * lh), text, font=mf, fill=col)
                cx += d.textlength(text, font=mf)
        boxes = [(1110, top + i * ((860 - top) / 4), W - 120, top + (i + 1) * ((860 - top) / 4) - 16) for i in range(4)]
    else:
        bw, bh = (W - 240 - 40) / 2, (860 - top - 30) / 2
        boxes = [(120 + c * (bw + 40), top + r * (bh + 30), 120 + c * (bw + 40) + bw, top + r * (bh + 30) + bh) for r in range(2) for c in range(2)]
    for i, (x0, y0, x1, y1) in enumerate(boxes):
        right = i == s["answer"]
        fill, out = (32, 26, 22), (70, 60, 52)
        if shown:
            fill, out = ((16, 60, 40), GREEN) if right else ((24, 20, 18), (45, 38, 33))
        d.rounded_rectangle([x0, y0, x1, y1], 18, fill=fill, outline=out, width=4 if shown and right else 2)
        d.text((x0 + 22, y0 + 14), "ABCD"[i], font=FT["h2"], fill=GREEN if shown and right else SAFFRON)
        of, ol = _fit(d, s["options"][i], "Montserrat-Bold.ttf", 36, x1 - x0 - 100, 2 if y1 - y0 < 150 else 3, 22)
        for j, ln in enumerate(ol):
            d.text((x0 + 80, y0 + 18 + j * (of.size + 6)), ln, font=of, fill=CREAM if not shown or right else MUTED)
    if think:
        d.ellipse([W - 300, 100, W - 130, 270], fill=SAFFRON)
        tw = d.textlength("5s", font=FT["title"])
        d.text((W - 215 - tw / 2, 140), "5s", font=FT["title"], fill=(18, 14, 10))
    if shown and s.get("concept"):
        c = f"Concept: {s['concept']}"[:48]
        d.text((W - 120 - d.textlength(c, font=FT["small"]), 126), c, font=FT["small"], fill=GREEN)


R.DRAW.update({"mcq": draw_mcq, "hook": draw_hook, "problem": draw_problem, "trace": draw_trace, "explain": draw_explain, "trick": draw_trick})
