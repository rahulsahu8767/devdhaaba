"""Draws the lesson video: 1920x1080 slides that change with the voice.

Scene types: title, bullets (revealed one by one), code (typed in an editor with syntax
colours, output panel at the end), flow (boxes + arrows lighting up), compare (two cards).
The spoken line is shown as a Hindi subtitle. Frames go to ffmpeg's concat demuxer with
exact durations, so a 35-minute lesson needs only ~1-2k images.
"""
import math
import subprocess
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
F = ROOT / "assets" / "fonts"
W, H = 1920, 1080
BG1, BG2 = (17, 14, 12), (34, 24, 18)
SAFFRON, CHAI, GREEN, CREAM, MUTED, BLUE = (255, 153, 51), (196, 132, 82), (52, 211, 153), (248, 240, 228), (150, 138, 125), (96, 165, 250)
CODE_COL = {"kw": (255, 121, 198), "str": (241, 250, 140), "num": (189, 147, 249), "com": (110, 120, 140),
            "name": (139, 233, 253), "fn": (80, 250, 123), "op": (255, 184, 108), "txt": (230, 230, 225)}


def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(F / name), size)


FT = {"title": font("Montserrat-ExtraBold.ttf", 70), "big": font("Montserrat-ExtraBold.ttf", 130),
      "h2": font("Montserrat-Bold.ttf", 46), "body": font("Montserrat-Bold.ttf", 44), "small": font("Montserrat-Bold.ttf", 28),
      "code": font("CascadiaMono.ttf", 36), "sub": font("Montserrat-Bold.ttf", 38), "fun": font("Fredoka.ttf", 40)}

_BG = None


def background() -> Image.Image:
    global _BG
    if _BG is None:
        img = Image.new("RGB", (W, H), BG1)
        d = ImageDraw.Draw(img)
        for y in range(H):
            t = y / H
            d.line([(0, y), (W, y)], fill=tuple(int(BG1[i] + (BG2[i] - BG1[i]) * t) for i in range(3)))
        mask = Image.new("L", (W, H), 0)
        ImageDraw.Draw(mask).ellipse([W - 700, -400, W + 300, 500], fill=120)
        img = Image.composite(Image.new("RGB", (W, H), (90, 52, 18)), img, mask.filter(ImageFilter.GaussianBlur(160)))
        d = ImageDraw.Draw(img)
        for x in range(0, W, 48):  # faint dot grid, like a notebook
            for y in range(120, H - 150, 48):
                d.point((x, y), fill=(52, 42, 34))
        _BG = img
    return _BG.copy()


def wrap(d: ImageDraw.ImageDraw, text: str, f: ImageFont.FreeTypeFont, width: int) -> list[str]:
    if not isinstance(text, str):  # the AI sometimes gives {"en": ...} or a number instead of plain text
        text = (text.get("en") or text.get("text") or text.get("hi") or " ".join(map(str, text.values()))) if isinstance(text, dict) else str(text)
    words, lines, cur = text.split(), [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if d.textlength(trial, font=f) <= width:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    return lines + [cur] if cur else lines


def chrome(img: Image.Image, head: str, chapter: str, sub: str, progress: float) -> None:
    d = ImageDraw.Draw(img)
    lw = d.textlength("DevDhaaba", font=FT["h2"])
    d.rounded_rectangle([40, 30, 80 + lw, 92], 16, fill=SAFFRON)
    d.text((60, 36), "DevDhaaba", font=FT["h2"], fill=(25, 18, 12))
    d.text((110 + lw, 46), head, font=FT["small"], fill=MUTED)
    tw = d.textlength(chapter, font=FT["small"])
    d.text((W - 50 - tw, 46), chapter, font=FT["small"], fill=CHAI)
    if sub:
        sf = FT["sub"] if not any("\u0900" <= ch <= "\u097f" for ch in sub) else font("Hind-Bold.ttf", 40)
        lines = wrap(d, sub, sf, W - 260)[:2]
        top = H - 70 - 58 * len(lines)
        d.rounded_rectangle([110, top - 14, W - 110, H - 56], 18, fill=(10, 8, 7))
        for i, ln in enumerate(lines):
            lw = d.textlength(ln, font=sf)
            d.text(((W - lw) / 2, top + i * 58), ln, font=sf, fill=CREAM)
    d.rectangle([0, H - 10, W, H], fill=(40, 32, 26))
    d.rectangle([0, H - 10, int(W * progress), H], fill=SAFFRON)


def draw_title(img, s, k, p):
    d = ImageDraw.Draw(img)
    d.text((120, 170), s.get("kicker", ""), font=FT["h2"], fill=SAFFRON)
    y = 240
    for ln in wrap(d, s["title"], FT["big"], W - 240)[:3]:
        d.text((120, y), ln, font=FT["big"], fill=CREAM)
        y += 150
    for i, b in enumerate(s.get("bullets", [])[: min(len(s.get("bullets", [])), k + 1)]):
        yy = y + 30 + i * 62
        d.polygon([(130, yy + 12), (130, yy + 40), (154, yy + 26)], fill=SAFFRON)
        d.text((175, yy), b, font=FT["body"], fill=GREEN if i == k else CREAM)


def draw_bullets(img, s, k, p):
    d = ImageDraw.Draw(img)
    d.text((120, 140), s["title"], font=FT["title"], fill=CREAM)
    d.rectangle([120, 232, 300, 238], fill=SAFFRON)
    bl, n = s["bullets"], len(s["say"])
    shown = min(len(bl), math.ceil((k + 1) * len(bl) / n))
    y = 300
    for i, b in enumerate(bl[:shown]):
        cur = i == shown - 1
        d.rounded_rectangle([120, y, W - 120, y + 96], 20, fill=(48, 36, 28) if cur else (30, 24, 20),
                            outline=SAFFRON if cur else None, width=3)
        d.ellipse([150, y + 28, 190, y + 68], fill=SAFFRON if cur else CHAI)
        d.text((162, y + 28), str(i + 1), font=FT["small"], fill=(20, 15, 10))
        d.text((220, y + 22), wrap(d, b, FT["body"], W - 400)[0], font=FT["body"], fill=CREAM)
        y += 116


def _tokens(code: str, lang: str):
    """Yields lines of (text, colour) using pygments."""
    from pygments import lex
    from pygments.lexers import get_lexer_by_name
    from pygments.token import Comment, Keyword, Name, Number, Operator, String
    try:
        lexer = get_lexer_by_name({"js": "javascript", "text": "text"}.get(lang, lang))
    except Exception:  # noqa: BLE001
        lexer = get_lexer_by_name("text")
    line, out = [], []
    for tok, val in lex(code, lexer):
        col = CODE_COL["txt"]
        if tok in Keyword or tok in Keyword.Type:
            col = CODE_COL["kw"]
        elif tok in String:
            col = CODE_COL["str"]
        elif tok in Number:
            col = CODE_COL["num"]
        elif tok in Comment:
            col = CODE_COL["com"]
        elif tok in Name.Function:
            col = CODE_COL["fn"]
        elif tok in Name.Class or tok in Name.Builtin:
            col = CODE_COL["name"]
        elif tok in Operator:
            col = CODE_COL["op"]
        parts = val.split("\n")
        for j, part in enumerate(parts):
            if part:
                line.append((part, col))
            if j < len(parts) - 1:
                out.append(line)
                line = []
    if line:
        out.append(line)
    while out and not "".join(t for t, _ in out[-1]).strip():
        out.pop()
    return out


def draw_code(img, s, k, p):
    d = ImageDraw.Draw(img)
    lines = _tokens(s["code"].rstrip("\n"), s.get("lang", "java"))
    total = sum(len(t) for ln in lines for t, _ in ln) or 1
    n = len(s["say"])
    typed = min(total, int(total * min(1.0, (k + p) / max(1, n - 1 if n > 2 else n))))
    has_out = bool(s.get("output")) and k == n - 1
    d.text((120, 120), s["title"], font=FT["h2"], fill=CREAM)
    x0, y0, x1 = 120, 190, W - 120 if not has_out else 1280
    lh, fs = (54, 42) if len(lines) <= 10 else ((44, 36) if len(lines) <= 14 else (38, 31))
    fnt = font("CascadiaMono.ttf", fs)
    y1 = min(H - 200, y0 + 80 + lh * max(len(lines), 6))
    d.rounded_rectangle([x0, y0, x1, y1], 22, fill=(22, 22, 30), outline=(60, 60, 78), width=2)
    for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        d.ellipse([x0 + 24 + i * 34, y0 + 20, x0 + 46 + i * 34, y0 + 42], fill=c)
    fname = {"java": "Main.java", "sql": "query.sql", "bash": "terminal", "js": "app.js", "yaml": "config.yml"}.get(s.get("lang"), "notes.txt")
    import re as _re
    m = _re.search(r"(?:class|record|interface|enum)\s+(\w+)", s["code"]) if s.get("lang", "java") == "java" else None
    fname = f"{m.group(1)}.java" if m else fname
    d.text((x0 + 140, y0 + 14), fname, font=FT["small"], fill=MUTED)
    left, cy, shown, cur_line = x0 + 90, y0 + 66, 0, 0
    cx = left
    for li, ln in enumerate(lines):
        if shown >= typed:
            break
        cur_line = li
        cx = left
        d.text((x0 + 22, cy), f"{li + 1:>2}", font=fnt, fill=(80, 80, 100))
        for text, col in ln:
            take = text[: max(0, typed - shown)]
            shown += len(text)
            d.text((cx, cy), take, font=fnt, fill=col)
            cx += d.textlength(take, font=fnt)
            if len(take) < len(text):
                break
        shown += 1
        cy += lh
    if typed < total:
        cy = max(cy, y0 + 66 + lh)
        d.rectangle([cx + 2, cy - lh + 4, cx + 18, cy - 6], fill=SAFFRON)  # cursor
    else:
        yy = y0 + 66 + cur_line * lh
        d.rectangle([x0 + 4, yy - 4, x0 + 10, yy + lh - 8], fill=SAFFRON)
    if has_out:
        d.rounded_rectangle([1310, y0, W - 120, y1], 22, fill=(8, 12, 10), outline=GREEN, width=2)
        d.text((1340, y0 + 18), "OUTPUT", font=FT["small"], fill=GREEN)
        oy = y0 + 70
        for ln in s["output"].splitlines()[:14]:
            for part in textwrap.wrap(ln, 22) or [""]:
                d.text((1340, oy), part, font=font("CascadiaMono.ttf", 30), fill=(200, 255, 220))
                oy += 40


def draw_flow(img, s, k, p):
    d = ImageDraw.Draw(img)
    d.text((120, 140), s["title"], font=FT["title"], fill=CREAM)
    steps, n = s["steps"][:6], len(s["say"])
    shown = min(len(steps), math.ceil((k + 1) * len(steps) / n))
    per_row = 3 if len(steps) > 4 else len(steps)
    bw, bh, gap = (W - 240 - (per_row - 1) * 110) / per_row, 170, 110
    for i, st in enumerate(steps):
        r, c = divmod(i, per_row)
        x, y = 120 + c * (bw + gap), 340 + r * 280
        on, cur = i < shown, i == shown - 1
        d.rounded_rectangle([x, y, x + bw, y + bh], 26, fill=(58, 40, 24) if cur else ((36, 28, 22) if on else (24, 20, 18)),
                            outline=SAFFRON if cur else (CHAI if on else (50, 42, 36)), width=4)
        lines = wrap(d, st, FT["h2"], bw - 40)[:2]
        for j, ln in enumerate(lines):
            lw = d.textlength(ln, font=FT["h2"])
            d.text((x + (bw - lw) / 2, y + bh / 2 - 30 * len(lines) + j * 58), ln, font=FT["h2"], fill=CREAM if on else (70, 60, 52))
        if i < len(steps) - 1 and c < per_row - 1:
            ax = x + bw + 14
            col = SAFFRON if i < shown - 1 else (60, 50, 44)
            d.line([ax, y + bh / 2, ax + gap - 28, y + bh / 2], fill=col, width=8)
            d.polygon([(ax + gap - 28, y + bh / 2 - 18), (ax + gap - 6, y + bh / 2), (ax + gap - 28, y + bh / 2 + 18)], fill=col)
        elif i < len(steps) - 1:  # elbow down to the next row's first box
            col = SAFFRON if i < shown - 1 else (60, 50, 44)
            mx, my, fx = x + bw / 2, y + bh + 55, 120 + bw / 2
            d.line([(mx, y + bh + 8), (mx, my), (fx, my), (fx, y + 262)], fill=col, width=7, joint="curve")
            d.polygon([(fx - 16, y + 256), (fx + 16, y + 256), (fx, y + 278)], fill=col)


def draw_compare(img, s, k, p):
    d = ImageDraw.Draw(img)
    d.text((120, 140), s["title"], font=FT["title"], fill=CREAM)
    L, R, n = s["left"], s["right"], len(s["say"])
    items = max(len(L["items"]), len(R["items"]))
    shown = min(items, math.ceil((k + 1) * items / n))
    for side, (x, col) in zip((L, R), ((120, BLUE), (W / 2 + 30, SAFFRON))):
        w = W / 2 - 150
        d.rounded_rectangle([x, 280, x + w, 860], 26, fill=(28, 24, 22), outline=col, width=4)
        d.rounded_rectangle([x, 280, x + w, 370], 26, fill=col)
        d.text((x + 34, 296), side.get("head", "")[:28], font=FT["h2"], fill=(18, 14, 10))
        for i, it in enumerate(side["items"][:shown]):
            for j, ln in enumerate(wrap(d, it, FT["body"], w - 110)[:2]):
                ty = 410 + i * 110 + j * 50
                if j == 0:
                    d.line([(x + 40, ty + 28), (x + 52, ty + 40), (x + 72, ty + 14)], fill=col, width=6)
                d.text((x + 90, ty), ln, font=FT["body"], fill=CREAM)


DRAW = {"title": draw_title, "bullets": draw_bullets, "code": draw_code, "flow": draw_flow, "compare": draw_compare}


def frame(s: dict, k: int, p: float, head: str, progress: float) -> Image.Image:
    img = background()
    DRAW[s["type"]](img, s, k, p)
    chrome(img, head, s.get("chapter", ""), s["say"][k]["en"] if k < len(s["say"]) else "", progress)
    return img


def render(scenes: list[dict], timings: list[list[float]], wav: Path, out: Path, head: str, work: Path) -> None:
    work.mkdir(parents=True, exist_ok=True)
    total = timings[-1][-1]
    entries, idx = [], 0
    for s, ts in zip(scenes, timings):
        for k in range(len(s["say"])):
            start, end = ts[k], ts[k + 1]
            steps = 1
            if s["type"] == "code":
                steps = max(1, min(14, int((end - start) / 0.18)))
            for j in range(steps):
                p = j / steps
                img = frame(s, k, p if s["type"] == "code" else 0.0, head, (start + (end - start) * p) / total)
                path = work / f"f{idx:05d}.png"
                img.save(path, compress_level=1)
                entries.append((path, (end - start) / steps))
                idx += 1
    lst = work / "list.txt"
    with lst.open("w", encoding="utf-8") as fh:
        for path, dur in entries:
            fh.write(f"file '{path.resolve().as_posix()}'\nduration {dur:.3f}\n")
        fh.write(f"file '{entries[-1][0].resolve().as_posix()}'\n")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-i", str(wav),
                    "-vf", "fps=24,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-tune", "stillimage",
                    "-crf", "20", "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", str(out)], check=True)


def thumbnail(day: int, title: str, tag: str, out: Path, track: str = "", label: str = "") -> None:
    img = background()
    d = ImageDraw.Draw(img)
    big = font("Montserrat-ExtraBold.ttf", 150)
    label = label or ("INTRO" if day == 0 else f"DAY {day}")
    lw = d.textlength(label, font=big)
    d.rounded_rectangle([80, 90, 160 + lw, 330], 40, fill=SAFFRON)
    d.text((120, 115), label, font=big, fill=(20, 14, 8))
    tf = font("Montserrat-ExtraBold.ttf", 118)
    lines = wrap(d, title, tf, W - 200)
    if len(lines) > 3:
        tf = font("Montserrat-ExtraBold.ttf", 92)
        lines = wrap(d, title, tf, W - 200)[:3]
    y = 390
    for ln in lines:
        d.text((90, y), ln, font=tf, fill=CREAM)
        y += tf.size + 22
    d.text((90, H - 150), tag, font=FT["h2"], fill=GREEN)
    if track:
        tw = d.textlength(track, font=FT["h2"])
        d.rounded_rectangle([W - 130 - tw, H - 165, W - 70, H - 85], 20, outline=SAFFRON, width=4)
        d.text((W - 100 - tw, H - 152), track, font=FT["h2"], fill=SAFFRON)
    d.text((W - 80 - d.textlength("DevDhaaba", font=FT["title"]), 120), "DevDhaaba", font=FT["title"], fill=SAFFRON)
    img.convert("RGB").save(out, quality=92)
