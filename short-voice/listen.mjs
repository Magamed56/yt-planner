// Слушает новые записи бесплатной моделью Gemini: голос слабый или живой, что сказано неразборчиво или не так.
// Запускается в том же workflow после tts.mjs. Если была прежняя запись того же дубля (папка PREV_DIR), модель
// сравнивает обе вслепую: где старая, где новая, ей не сообщают, порядок перемешан.
// Итог — out/listen.json. Ошибка или квота запись не портят: проверка просто останется пустой.
import { createHash } from "node:crypto";
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const dir = path.dirname(fileURLToPath(import.meta.url));
const out = process.env.OUT_DIR ?? path.join(dir, "out"), prev = process.env.PREV_DIR ?? "";
const BASE = process.env.GEMINI_BASE ?? "https://generativelanguage.googleapis.com/v1beta";
const keys = [process.env.GEMINI_API_KEY, process.env.GEMINI_API_KEY_2].map((k) => k?.trim()).filter(Boolean);
const MODELS = ["gemini-3.8-flash", "gemini-3.5-flash-lite"];
const file = path.join(out, "listen.json");
const result = existsSync(file) ? JSON.parse(readFileSync(file, "utf8")) : {};
const texts = JSON.parse(readFileSync(path.join(dir, "texts.json"), "utf8"));
const fresh = JSON.parse(readFileSync(path.join(out, "report.json"), "utf8")).jobs.filter((j) => !j.kept && !j.error).map((j) => j.id);
const lines = {};
for (const ep of texts)
  for (const s of ep.scenes ?? []) (lines[`${ep.id}-${s.speaker ?? "main"}`] ??= { language: ep.language, text: [] }).text.push(s.text);

// "listen": true у дубля — послушать и ту запись, что сделана раньше, если её ещё не слушали.
const asked = texts.filter((ep) => ep.listen).flatMap((ep) => Object.keys(lines).filter((id) => id.startsWith(`${ep.id}-`) && !id.slice(ep.id.length + 1).includes("-")));
const done = [...new Set([...fresh, ...asked.filter((id) => !result[id] && existsSync(path.join(out, `${id}.wav`)))])];

const num = { type: "INTEGER" }, str = { type: "STRING" };
const obj = (p) => ({ type: "OBJECT", properties: p, required: Object.keys(p) });
const schema = (two) => obj({
  ratings: { type: "ARRAY", items: obj({ recording: str, energy: num, intonation: num, clarity: num, naturalness: num, native_accent: num, comment: str }) },
  ...(two && { stronger: str }),
  lines: { type: "ARRAY", items: obj({ recording: str, line: num, energy: num, weak: { type: "BOOLEAN" }, problem: str }) },
  wrong_words: { type: "ARRAY", items: obj({ recording: str, line: num, expected: str, heard: str }) },
});

async function ask(id, takes, first) {
  const { text, language } = lines[id];
  const parts = [{ text: [
    `You are a strict voice director. Language: ${language ?? "ru-RU"}. ${takes.length > 1 ? "Two recordings (A and B) of the same script, in no particular order." : "One recording (A) of a script."}`,
    "Listen to the actual audio; do not guess from the text. Rate each recording from 1 to 10: energy (1 = weak, sleepy; 10 = full, strong, engaging), intonation (1 = monotone), clarity, naturalness, native_accent.",
    takes.length > 1 ? "stronger: A, B or same." : "",
    "lines: for every numbered line of every recording give its energy (1-10), weak = true if the voice sounds weak, quiet, flat or fades, and problem (empty string if none).",
    "wrong_words: only words that are really mispronounced, missing or extra.",
    "Write comment and problem in Russian, short.",
    "Script:", ...text.map((t, i) => `${i + 1}. ${t}`),
  ].filter(Boolean).join("\n") }];
  for (const t of takes) parts.push({ text: `Recording ${t.name}:` }, { inlineData: { mimeType: "audio/wav", data: readFileSync(t.file).toString("base64") } });
  const body = { contents: [{ role: "user", parts }], generationConfig: { temperature: 0.2, responseMimeType: "application/json", responseSchema: schema(takes.length > 1) } };
  const order = [...keys.entries()].slice(first).concat([...keys.entries()].slice(0, first));
  for (const model of MODELS) for (const [i, key] of order) {
    try {
      const r = await fetch(`${BASE}/models/${model}:generateContent`, { method: "POST", signal: AbortSignal.timeout(110_000), headers: { "x-goog-api-key": key, "Content-Type": "application/json" }, body: JSON.stringify(body) });
      const t = await r.text();
      if (!r.ok) throw new Error(`HTTP ${r.status}: ${t.slice(0, 250)}`);
      const answer = (JSON.parse(t).candidates?.[0]?.content?.parts ?? []).filter((p) => p.text && !p.thought).map((p) => p.text).join("");
      return { model, ...JSON.parse(answer) };
    } catch (e) {
      console.warn(`× ${id} · ${model} · ключ ${i + 1}: ${String(e.message).split(key).join("***")}`);
    }
  }
  return null;
}

// Два потока, по одному на ключ: слушает модель долго, а квоты у ключей раздельные.
const queue = done.filter((d) => lines[d]);
async function lane(first) {
  for (let id; (id = queue.shift()); ) {
    const now = path.join(out, `${id}.wav`), old = path.join(prev, `${id}.wav`);
    const takes = [{ which: "new", file: now }];
    if (prev && existsSync(old) && !readFileSync(old).equals(readFileSync(now))) takes.push({ which: "old", file: old });
    if (takes.length > 1 && createHash("sha256").update(readFileSync(now)).digest()[0] % 2) takes.reverse();
    takes.forEach((t, i) => { t.name = "AB"[i]; });
    const t0 = Date.now(), r = await ask(id, takes, first);
    if (r) {
      result[id] = { at: new Date().toISOString(), which: Object.fromEntries(takes.map((t) => [t.name, t.which])), ...r };
      writeFileSync(file, JSON.stringify(result, null, 2));
      console.log(`OK ${id} (${Math.round((Date.now() - t0) / 1000)} с): ${r.ratings.map((x) => `${result[id].which[x.recording] ?? x.recording} сила ${x.energy}, интонация ${x.intonation}, ясность ${x.clarity}`).join(" · ")}`);
    }
    await new Promise((res) => setTimeout(res, Number(process.env.LISTEN_PAUSE_MS ?? 8_000)));
  }
}
await Promise.all(keys.map((_, i) => lane(i)));
