"""Runs a small Python / Java / JavaScript program and returns its stdout, so every
'guess the output' question is checked against the real output before it reaches a video."""
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def norm(s: str) -> str:
    return "\n".join(ln.rstrip() for ln in str(s).strip().splitlines())


def run(code: str, lang: str, timeout: int = 20) -> str | None:
    """stdout of the program, or None if this language can't be run here or the program fails."""
    lang = (lang or "").lower()
    work = Path(tempfile.mkdtemp(prefix="rc_"))
    try:
        if lang in ("python", "py"):
            (work / "m.py").write_text(code, encoding="utf-8")
            cmd = [sys.executable, "m.py"]
        elif lang == "java":
            m = re.search(r"public\s+class\s+(\w+)", code)
            name = m.group(1) if m else "Main"
            (work / f"{name}.java").write_text(code, encoding="utf-8")
            r = subprocess.run(["javac", f"{name}.java"], cwd=work, capture_output=True, text=True, timeout=120)
            if r.returncode:
                return None
            cmd = ["java", "-cp", ".", name]
        elif lang in ("javascript", "js") and shutil.which("node"):
            (work / "m.js").write_text(code, encoding="utf-8")
            cmd = ["node", "m.js"]
        else:
            return None
        r = subprocess.run(cmd, cwd=work, capture_output=True, text=True, timeout=timeout)
        return norm(r.stdout) if r.returncode == 0 else None
    except Exception:  # noqa: BLE001
        return None
    finally:
        shutil.rmtree(work, ignore_errors=True)


def runnable(lang: str) -> bool:
    return (lang or "").lower() in ("python", "py", "java") or ((lang or "").lower() in ("javascript", "js") and bool(shutil.which("node")))
