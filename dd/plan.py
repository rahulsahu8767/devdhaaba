"""Reads a track's syllabus into a list of days. Two tracks (two YouTube playlists):

  java: Java Full-Stack + AI Developer (syllabus/roadmap.txt, 26 weeks)
  ai:   AI Engineer with Python      (syllabus/ai_roadmap.txt, 17 weeks)

Day 0 of each track is its hand-written intro. Each week: 5 lessons, 1 DSA/Lab day, 1 project day.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

TRACKS = {
    "java": {"file": "roadmap.txt", "name": "Java Full-Stack + AI Developer", "prefix": "Java Day", "lang": "java",
             "playlist": "Java Full Stack + AI Developer Roadmap (Hindi) | DevDhaaba",
             "playlist_desc": "26 hafte ka free Java Full-Stack + AI course, Hinglish mein: Core Java, SQL, Spring Boot, "
                              "Docker, AWS, Kafka, Microservices, React, AI (RAG, Agents), System Design. Roz 1 lesson + har hafte 1 project.",
             "keywords": ["java full stack course hindi", "java tutorial hindi", "spring boot hindi", "java developer roadmap", "backend developer"]},
    "ai": {"file": "ai_roadmap.txt", "name": "AI Engineer (Python)", "prefix": "AI Engineer Day", "lang": "python",
           "playlist": "AI Engineer Roadmap 2027 (Hindi) | Python, LLM, RAG, Agents | DevDhaaba",
           "playlist_desc": "17 hafte ka free AI Engineer course, Hinglish mein: Python, FastAPI, SQL, LLM, Prompt Engineering, "
                            "RAG + Vector DB, LangChain, LangGraph, AI Agents, MCP, Docker, LLMOps, AI System Design aur production projects.",
           "keywords": ["ai engineer roadmap hindi", "generative ai course hindi", "python for ai hindi", "langchain hindi", "rag tutorial hindi"]},
}


def load(track: str = "java") -> list[dict]:
    days, week = [], None
    for raw in (ROOT / "syllabus" / TRACKS[track]["file"]).read_text(encoding="utf-8").splitlines():
        if not raw.strip() or raw.startswith("#"):
            continue
        kind, *parts = [p.strip() for p in raw.split("|")]
        if kind == "W":
            week = {"n": (week["n"] + 1) if week else 1, "title": parts[0], "phase": parts[1]}
            continue
        title = parts[0]
        day = {"day": len(days) + 1, "week": week["n"], "week_title": week["title"], "phase": week["phase"],
               "kind": "project" if kind == "P" else ("dsa" if title.startswith(("DSA", "Lab")) else "lesson"),
               "title": title, "points": [p.strip() for p in parts[1].split(";") if p.strip()],
               "practice" if kind == "L" else "stack": parts[2], "track": track}
        day["slot"] = sum(1 for d in days if d["week"] == week["n"]) + 1
        days.append(day)
    return days


if __name__ == "__main__":
    for t in TRACKS:
        ds = load(t)
        print(t, len(ds), "days,", ds[-1]["week"], "weeks,", sum(d["kind"] == "project" for d in ds), "projects")
