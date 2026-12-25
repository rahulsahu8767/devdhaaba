// DevDhaaba site: roadmap + lesson pages, quiz, XP ("chai cups"), streak, doubt box. Progress lives in localStorage.
const WORKER = "https://devdhaaba-doubt.rahulsahu-ai.workers.dev/ask";
const LEVELS = [[0, "Chotu"], [150, "Waiter"], [400, "Tandoor Master"], [900, "Head Chef"], [1800, "Dhaaba Owner"]];
const $ = (s) => document.querySelector(s);
const app = $("#app");
const TRACKS = { java: "Java Full-Stack + AI", ai: "AI Engineer (Python)" };
let IDX = {}, INDEX = null, TRACK = "java", VIDEOS = {};

const store = {
  get() { try { return JSON.parse(localStorage.getItem("dd") || "{}"); } catch { return {}; } },
  set(v) { localStorage.setItem("dd", JSON.stringify(v)); },
};
function prog() { const p = store.get(); p.done ||= {}; p.quiz ||= {}; p.xp ||= 0; p.days ||= []; p.chats ||= {}; return p; }

function addXP(n, why) {
  const p = prog(); p.xp += n;
  const today = new Date().toISOString().slice(0, 10);
  if (!p.days.includes(today)) p.days.push(today);
  store.set(p); hud(); if (why) toast(`+${n} ☕ ${why}`);
}
function streak(days) {
  const set = new Set(days); let s = 0; const d = new Date();
  if (!set.has(d.toISOString().slice(0, 10))) d.setDate(d.getDate() - 1);
  while (set.has(d.toISOString().slice(0, 10))) { s++; d.setDate(d.getDate() - 1); }
  return s;
}
function hud() {
  const p = prog();
  $("#xp").textContent = p.xp; $("#streak").textContent = streak(p.days);
  $("#level").textContent = LEVELS.filter(([x]) => p.xp >= x).pop()[1];
}
function toast(t) {
  const el = document.createElement("div"); el.className = "toast"; el.textContent = t;
  document.body.appendChild(el); setTimeout(() => el.remove(), 2200);
}
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const md = (s) => marked.parse(String(s || ""));
function highlight() { document.querySelectorAll("pre code").forEach((b) => hljs.highlightElement(b)); }

async function load() {
  for (const t of Object.keys(TRACKS)) {
    try { IDX[t] = await (await fetch(`${t}/index.json?` + Date.now())).json(); } catch { IDX[t] = { days: [], ready: [] }; }
  }
  try { VIDEOS = await (await fetch("videos.json?" + Date.now())).json(); } catch { VIDEOS = {}; }
  hud(); route(); window.addEventListener("hashchange", route);
}

function route() {
  const m = location.hash.match(/#\/(java|ai)(?:\/day\/(\d+))?/);
  TRACK = m ? m[1] : (localStorage.getItem("dd-track") || "java");
  localStorage.setItem("dd-track", TRACK);
  INDEX = IDX[TRACK];
  window.scrollTo(0, 0);
  m && m[2] !== undefined ? lesson(+m[2]) : home();
}

function home() {
  const p = prog(), ready = new Set(INDEX.ready), total = INDEX.days.length;
  const K = (n) => `${TRACK}-${n}`;
  const done = INDEX.days.filter((d) => p.done[K(d.day)]).length;
  const weeks = {};
  INDEX.days.forEach((d) => (weeks[d.week] ||= []).push(d));
  const next = INDEX.days.find((d) => ready.has(d.day) && !p.done[K(d.day)]);
  let h = `<nav class="tabs">${Object.entries(TRACKS).map(([t, name]) =>
    `<a href="#/${t}" class="${t === TRACK ? "on" : ""}">${name}</a>`).join("")}</nav><section class="hero">
    ${TRACK === "java"
      ? `<div class="big">26 hafte. <b>26 projects.</b> Job-ready Java developer.</div>
    <p>Java Core → SQL → Spring Boot → Docker/AWS/K8s → Redis/Kafka → Microservices → React → AI (RAG, Agents, MCP) → System Design → Job.</p>`
      : `<div class="big">17 hafte. <b>17 projects.</b> Job-ready AI Engineer.</div>
    <p>Python → FastAPI → SQL → LLM + Prompting → RAG + Vector DB → LangChain → LangGraph Agents → MCP → Docker/Cloud → LLMOps → AI System Design → Job.</p>`}
    <p class="muted">Roz naya video (30-40 min), yahan uske notes, quiz aur doubt box.</p>
    <div class="bar"><i style="width:${(done / total) * 100}%"></i></div>
    <p class="muted">${done} / ${total} din poore • ${ready.size} lessons ab tak aaye</p>
    ${next ? `<a class="btn" href="#/${TRACK}/day/${next.day}">▶ Aage padho: ${next.day ? "Day " + next.day : "Intro"}</a>` : ""}
  </section>
  <p class="muted">Roz ka plan (2 ghante): 40 min video • 20 min notes + quiz • 45 min khud code • 15 min DSA. Weekend: project khud banao.</p>`;
  for (const [w, days] of Object.entries(weeks)) {
    const wd = days.filter((d) => p.done[K(d.day)]).length;
    const open = days.some((d) => d === next) ? "open" : "";
    h += `<details class="week" ${open}><summary>${w == 0 ? "Shuruaat" : `Week ${w}: ${esc(days[0].week_title)}`}
      <small>${days[0].phase || ""} • ${wd}/${days.length}</small></summary><div class="days">`;
    for (const d of days) {
      const cls = ["day", d.kind, p.done[K(d.day)] ? "done" : "", ready.has(d.day) ? "" : "locked"].join(" ");
      const n = d.day === 0 ? "▶" : p.done[K(d.day)] ? "✓" : d.day;
      h += `<a class="${cls}" href="#/${TRACK}/day/${d.day}"><span class="n">${n}</span><span class="t">${
        d.kind === "project" ? "🛠️ " : d.kind === "dsa" ? "🧩 " : ""}${esc(d.title)}${ready.has(d.day) ? "" : " 🔒"}</span></a>`;
    }
    h += `</div></details>`;
  }
  app.innerHTML = h;
}

async function lesson(n) {
  const meta = INDEX.days.find((d) => d.day === n);
  if (!meta || !INDEX.ready.includes(n)) { app.innerHTML = `<p>🔒 Ye lesson abhi aaya nahi. Roz ek naya aata hai.</p><a class="btn" href="#/${TRACK}">Roadmap</a>`; return; }
  app.innerHTML = `<p class="muted">Loading...</p>`;
  const data = await (await fetch(`${TRACK}/lessons/day${String(n).padStart(3, "0")}.json`)).json();
  const key = `${TRACK}-${n}`, p = prog(), vid = VIDEOS[key];
  const kind = { project: "🛠️ Project day", dsa: "🧩 DSA day", intro: "▶ Intro", lesson: "📘 Lesson" }[meta.kind];
  let h = `<p><span class="tag">${TRACKS[TRACK]}</span><span class="tag">${n ? `Week ${meta.week} • Day ${n}` : "Intro"}</span><span class="tag">${kind}</span></p>
    <h1>${esc(meta.title)}</h1><p class="muted">${esc(data.summary)}</p>`;
  h += vid ? `<div class="video"><iframe src="https://www.youtube-nocookie.com/embed/${vid}" allowfullscreen loading="lazy"></iframe></div>`
           : `<div class="soon">🎬 Video YouTube par aa rahi hai (DevDhaaba channel). Tab tak notes padho!</div>`;
  h += `<h2>📒 Notes</h2>`;
  data.sections.forEach((s, i) => { h += `<div class="notes"><h3>${i + 1}. ${esc(s.point.split(/[;:]/)[0])}</h3>${md(s.notes)}</div>`; });
  if (data.practice) h += `<h2>🛠️ Practice (khud karo!)</h2><div class="notes">${md(data.practice)}</div>`;
  if (data.interview?.length) {
    h += `<h2>🎤 Interview mein</h2>` + data.interview.map((q) => `<details class="iq"><summary>${esc(q.q)}</summary>${md(q.a)}</details>`).join("");
  }
  if (data.quiz?.length) {
    h += `<h2>🧠 Quiz</h2><div class="quiz">` + data.quiz.map((q, i) => `<div class="q" data-i="${i}"><b>Q${i + 1}. ${esc(q.q)}</b>
      ${q.options.map((o, j) => `<button class="opt" data-j="${j}">${esc(o)}</button>`).join("")}<div class="why" hidden>${esc(q.why)}</div></div>`).join("") + `</div>`;
  }
  h += `<div class="doubt"><h2 style="margin-top:0">🙋 Doubt box</h2>
    <p class="muted">Kuch samajh nahi aaya? Yahan poocho: Ustaad (AI teacher) isi lesson ke hisaab se samjhayega. Hindi/Hinglish/English, kuch bhi chalega.</p>
    <div id="chat"></div>
    <textarea id="q" placeholder="Jaise: JVM aur JRE mein exact farak kya hai? Ya apna error paste karo..."></textarea>
    <p><button class="btn" id="ask">Poocho</button> <span class="muted" id="left"></span></p></div>`;
  h += `<p style="margin-top:26px"><button class="btn" id="done" ${p.done[key] ? "disabled" : ""}>${p.done[key] ? "✓ Ho gaya" : "✓ Lesson + practice poora (+20 ☕)"}</button></p>`;
  const prev = INDEX.ready.includes(n - 1), nxt = INDEX.ready.includes(n + 1);
  h += `<div class="nav">${prev ? `<a class="btn ghost" href="#/${TRACK}/day/${n - 1}">← Pichla</a>` : "<span></span>"}
    <a class="btn ghost" href="#/${TRACK}">Roadmap</a>${nxt ? `<a class="btn ghost" href="#/${TRACK}/day/${n + 1}">Agla →</a>` : "<span></span>"}</div>`;
  app.innerHTML = h; highlight();

  document.querySelectorAll(".quiz .q").forEach((box) => {
    const i = +box.dataset.i, q = data.quiz[i], qk = `${key}-${i}`;
    const show = (j) => {
      box.querySelectorAll(".opt").forEach((b, k) => { b.disabled = true; if (k === q.answer) b.classList.add("ok"); else if (k === j) b.classList.add("bad"); });
      box.querySelector(".why").hidden = false;
    };
    if (qk in prog().quiz) show(prog().quiz[qk]);
    box.querySelectorAll(".opt").forEach((b) => b.onclick = () => {
      const j = +b.dataset.j, pp = prog(); pp.quiz[qk] = j; store.set(pp); show(j);
      j === q.answer ? addXP(5, "sahi jawab!") : toast("Galat 😅 explanation padho");
    });
  });
  $("#done").onclick = () => {
    const pp = prog(); if (pp.done[key]) return; pp.done[key] = Date.now(); store.set(pp);
    addXP(20, "lesson poora!"); $("#done").disabled = true; $("#done").textContent = "✓ Ho gaya";
  };
  const chatBox = $("#chat"), context = data.sections.map((s) => s.notes).join("\n").slice(0, 3000);
  const history = prog().chats[key] || [];
  const paint = () => { chatBox.innerHTML = history.map((m) => m.role === "user"
    ? `<p><b>Tum:</b> ${esc(m.content)}</p>` : `<div class="answer">${md(m.content)}</div>`).join(""); highlight(); };
  paint();
  $("#ask").onclick = async () => {
    const q = $("#q").value.trim(); if (!q) return;
    $("#ask").disabled = true; $("#ask").textContent = "Soch raha hoon...";
    try {
      const r = await fetch(WORKER, { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ q, track: TRACKS[TRACK], lesson: meta.title, context, history: history.slice(-6) }) });
      const j = await r.json();
      history.push({ role: "user", content: q }, { role: "assistant", content: j.text || "Kuch gadbad hui, phir try karo." });
      const pp = prog(); pp.chats[key] = history.slice(-20); store.set(pp);
      $("#q").value = ""; paint(); if (r.ok) addXP(2, "accha sawaal!");
      if (j.left !== undefined) $("#left").textContent = `Aaj ${j.left} sawaal aur`;
    } catch { toast("Network error, phir try karo"); }
    $("#ask").disabled = false; $("#ask").textContent = "Poocho";
  };
}

load();
