// DevDhaaba doubt box: answers the learner's doubts in the context of the lesson he is on.
// Free: Cloudflare Workers AI, only the DevDhaaba site may call it, at most CAP calls a day.
const MODEL = "@cf/meta/llama-3.3-70b-instruct-fp8-fast";
const CAP = 80;
const ORIGINS = ["https://rahulsahu8767.github.io", "http://localhost:8770"];

const TUTOR = `You are "Ustaad", the senior developer teacher of DevDhaaba, which has two courses: Java Full-Stack + AI
Developer, and AI Engineer (Python: FastAPI, LLMs, RAG, LangChain, LangGraph, agents, MCP). The learner is a fresher
who wants a developer / AI engineer job. Answer in simple Roman Hinglish
(Hindi + English in Latin letters). Keep technical words in English (class, object, API, thread...).
How to answer:
- First a 1-2 line direct answer, then explain step by step with a real-life Indian example (chai stall, UPI, Zomato...).
- Give a small correct code example (Java for the Java course, Python for the AI course, or SQL/bash/JS if needed) in a fenced code block, with its output.
- If it is often asked in interviews, end with one line "Interview tip:".
- If the doubt contains a wrong idea, gently correct it and say why.
- If you are not sure (version-specific details), say so honestly and tell him what to check in the official docs.
- **Bold** key words, short paragraphs, usually 120-350 words.
- Only answer learning/career-in-tech questions; otherwise politely bring him back to the lesson.`;

function cors(origin) {
  return {
    "Access-Control-Allow-Origin": ORIGINS.includes(origin) ? origin : ORIGINS[0],
    "Access-Control-Allow-Methods": "POST, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type",
    "Vary": "Origin",
  };
}
const json = (obj, status, origin) =>
  new Response(JSON.stringify(obj), { status, headers: { "Content-Type": "application/json", ...cors(origin) } });
const clip = (s, n) => String(s || "").slice(0, n);

export default {
  async fetch(req, env) {
    const origin = req.headers.get("Origin") || "";
    if (req.method === "OPTIONS") return new Response(null, { headers: cors(origin) });
    if (req.method !== "POST" || !ORIGINS.includes(origin)) return json({ error: "not allowed" }, 403, origin);
    if (new URL(req.url).pathname !== "/ask") return json({ error: "not found" }, 404, origin);

    const key = `devdhaaba-cap:${new Date().toISOString().slice(0, 10)}`;
    const used = Number((await env.KV.get(key)) || 0);
    if (used >= CAP) return json({ error: "cap", text: "Aaj ke sawaal poore ho gaye (free limit). Kal phir poochna! 🙏" }, 429, origin);
    await env.KV.put(key, String(used + 1), { expirationTtl: 172800 });

    let body;
    try { body = await req.json(); } catch { return json({ error: "bad json" }, 400, origin); }
    const q = clip(body.q, 1500).trim();
    if (!q) return json({ error: "empty" }, 400, origin);
    const lesson = clip(body.track, 40) + ": " + clip(body.lesson, 160), context = clip(body.context, 3000);
    const history = (Array.isArray(body.history) ? body.history : []).slice(-6)
      .map((m) => ({ role: m.role === "assistant" ? "assistant" : "user", content: clip(m.content, 1500) }));
    const messages = [
      { role: "system", content: TUTOR + (lesson ? `\n\nHe is on the lesson "${lesson}". Lesson notes (context):\n${context}` : "") },
      ...history,
      { role: "user", content: q },
    ];
    try {
      const r = await env.AI.run(MODEL, { messages, max_tokens: 1000, temperature: 0.4 });
      return json({ text: String(r.response || "").trim(), left: CAP - used - 1 }, 200, origin);
    } catch (e) {
      return json({ error: "ai", text: "AI abhi busy hai, thodi der baad try karo." }, 502, origin);
    }
  },
};
