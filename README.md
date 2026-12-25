# DevDhaaba ☕

Free, 26-week **Java Full-Stack + AI Developer** course in Hinglish: one 30-40 min lesson video a day,
one project build every week, and a website with notes, quizzes, XP and an AI doubt box.

- Website: https://rahulsahu8767.github.io/devdhaaba/
- Syllabus: [syllabus/roadmap.txt](syllabus/roadmap.txt) (182 days: 5 lessons + 1 DSA day + 1 project day per week)

## How it runs (no manual work)
`.github/workflows/daily.yml` runs every day at 04:00 IST:
1. `dd/writer.py` expands the day's outline into scenes + notes + quiz with free AI (Gemini or Cloudflare Workers AI). Java snippets are compiled with `javac`; broken ones are fixed or shown as plain text.
2. `dd/voice.py` makes the Hindi voice with edge-tts, `dd/render.py` draws the slides (code typing, flow diagrams, comparisons, Hindi subtitles) and encodes the video.
3. Lesson data goes to `docs/` (GitHub Pages site), the video goes to a release `dayNNN`.

A small private job uploads each release to YouTube. `worker/` is the doubt-box Cloudflare Worker.

Secrets (repo Settings > Secrets > Actions): `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`, optional `GEMINI_API_KEY`.
