// Проба: какие модели озвучки Gemini доступны ключам и есть ли у них дневной лимит. Ключ только в заголовке.
import { mkdirSync, writeFileSync } from "node:fs";
import path from "node:path";
const dir = path.dirname(new URL(import.meta.url).pathname);
const out = path.join(dir, "out"); mkdirSync(out, { recursive: true });
const BASE = "https://generativelanguage.googleapis.com/v1beta";
const keys = [process.env.GEMINI_API_KEY, process.env.GEMINI_API_KEY_2].map((k) => (k ?? "").trim()).filter(Boolean);
const TEXT = "Энергично и тепло, как ведущий научпоп-канала.\n\nЛуна падает на Землю прямо сейчас. Каждую секунду. И всё время промахивается. Брось камень — упадёт рядом. Брось сильнее — дальше. А если бросить так быстро, что Земля под ним успеет закруглиться? Он будет падать вечно. Это и есть орбита. Луна летит вбок со скоростью километр в секунду. Поэтому падает мимо. А вы это знали?";
const log = [];
const say = (s) => { console.log(s); log.push(s); };
async function req(url, key, body) {
  const r = await fetch(url, { method: body ? "POST" : "GET", signal: AbortSignal.timeout(180000), headers: { "x-goog-api-key": key, "Content-Type": "application/json" }, body: body ? JSON.stringify(body) : undefined });
  const t = await r.text();
  return { ok: r.ok, status: r.status, t };
}
function wav(b64, rate = 24000) {
  const pcm = Buffer.from(b64, "base64"), h = Buffer.alloc(44);
  h.write("RIFF", 0); h.writeUInt32LE(36 + pcm.length, 4); h.write("WAVEfmt ", 8); h.writeUInt32LE(16, 16); h.writeUInt16LE(1, 20); h.writeUInt16LE(1, 22);
  h.writeUInt32LE(rate, 24); h.writeUInt32LE(rate * 2, 28); h.writeUInt16LE(2, 32); h.writeUInt16LE(16, 34); h.write("data", 36); h.writeUInt32LE(pcm.length, 40);
  return Buffer.concat([h, pcm]);
}
for (const [ki, key] of keys.entries()) {
  const l = await req(`${BASE}/models?pageSize=1000`, key);
  if (!l.ok) { say(`ключ ${ki + 1}: список моделей HTTP ${l.status}`); continue; }
  const all = JSON.parse(l.t).models ?? [];
  const tts = all.filter((m) => /tts|audio|speech/i.test(m.name));
  say(`ключ ${ki + 1}: всего моделей ${all.length}; про звук: ${tts.map((m) => m.name.replace("models/", "") + "[" + (m.supportedGenerationMethods ?? []).join(",") + "]").join(" ")}`);
  for (const m of tts) {
    const name = m.name.replace("models/", "");
    if (/3\.8-flash/.test(name) || !(m.supportedGenerationMethods ?? []).includes("generateContent")) continue;
    const r = await req(`${BASE}/models/${name}:generateContent`, key, {
      contents: [{ parts: [{ text: TEXT }] }],
      generationConfig: { responseModalities: ["AUDIO"], speechConfig: { voiceConfig: { prebuiltVoiceConfig: { voiceName: "Charon" } } } },
    });
    if (!r.ok) { say(`  ${name} · ключ ${ki + 1}: HTTP ${r.status} ${r.t.replace(/\s+/g, " ").slice(0, 220)}`); continue; }
    const p = JSON.parse(r.t).candidates?.[0]?.content?.parts?.find((x) => x.inlineData?.data)?.inlineData;
    if (!p) { say(`  ${name} · ключ ${ki + 1}: нет аудио`); continue; }
    const f = `${name}-k${ki + 1}.wav`; writeFileSync(path.join(out, f), wav(p.data));
    say(`  ${name} · ключ ${ki + 1}: ГОТОВО ${f}`);
  }
}
writeFileSync(path.join(out, "probe.txt"), log.join("\n"));
