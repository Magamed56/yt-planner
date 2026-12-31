// Озвучка коротких роликов «Суть за минуту» (short-voice/texts.json) через Gemini TTS.
// Голоса закреплены владельцем канала (31.12.2026) и одинаковы во всех выпусках — не менять без его слова:
//   main (рассказчик) — Achird, second (второй персонаж) — Puck, модель — gemini-3.8-flash-tts.
// Выпуск: { id, scenes: [{ speaker?: "main" | "second", emotion?: "…", text }] }.
// Каждый персонаж — отдельный запрос и файл: out/<id>-main.wav, out/<id>-second.wav. Сцены персонажа
// идут абзацами одного текста (один дубль — ровный голос, и квота Gemini — 1 запрос на персонажа),
// эмоция сцены дописывается к стилю персонажа.
// Выпуск может задать свой стиль персонажа: styles: { main: "…", second: "…" } — голос при этом тот же.
// Результат — ветка claude/short-voice-out (перезаписывается) и артефакт запуска.
// Ключ — только в заголовке, в лог не пишется.
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import path from "node:path";

const dir = path.dirname(new URL(import.meta.url).pathname);
const texts = JSON.parse(readFileSync(path.join(dir, "texts.json"), "utf8"));
const BASE = "https://generativelanguage.googleapis.com/v1beta";
const keys = [process.env.GEMINI_API_KEY, process.env.GEMINI_API_KEY_2].map((k) => (k ?? "").trim()).filter(Boolean);
if (!keys.length) {
  console.error("Нет секрета GEMINI_API_KEY — озвучивать нечем.");
  process.exit(1);
}
const SPEAKERS = {
  main: {
    voice: "Achird",
    // Стиль рассказчика — слово в слово от владельца.
    style: "Speak like a real young man telling a funny personal story to his best friend. Warm, natural, spontaneous, expressive and emotionally engaging. Start with playful curiosity. Vary pitch, speed and intensity naturally. Use subtle breaths, short dramatic pauses, genuine surprise and a smiling voice. Deliver the final punchline with dry humor and a slight pause before it. Brisk conversational pace. Avoid robotic rhythm, exaggerated acting and commercial announcer delivery. Read only the provided script.",
  },
  second: {
    voice: "Puck",
    style: "Speak like a real person in a spontaneous everyday conversation with a close friend. Warm, natural, expressive and emotionally engaging. Vary pitch, speed and intensity naturally, with a smiling voice. Brisk conversational pace. Avoid robotic rhythm, exaggerated acting and commercial announcer delivery. Read only the provided script.",
  },
};
const VOICE = SPEAKERS.main.voice;
const STYLE = SPEAKERS.main.style;
// Только эта модель: запасная звучит иначе, а голос должен совпадать от выпуска к выпуску.
// Кончилась квота — запуск падает, озвучку повторяют позже.
const models = ["gemini-3.8-flash-tts"];
const isLegacy = (m) => /preview|^gemini-2\.|^gemini-3\.[01]-/.test(m);

// PCM 16 бит моно → WAV.
function wav(pcm, rate) {
  const h = Buffer.alloc(44);
  h.write("RIFF", 0);
  h.writeUInt32LE(36 + pcm.length, 4);
  h.write("WAVEfmt ", 8);
  h.writeUInt32LE(16, 16);
  h.writeUInt16LE(1, 20);
  h.writeUInt16LE(1, 22);
  h.writeUInt32LE(rate, 24);
  h.writeUInt32LE(rate * 2, 28);
  h.writeUInt16LE(2, 32);
  h.writeUInt16LE(16, 34);
  h.write("data", 36);
  h.writeUInt32LE(pcm.length, 40);
  return Buffer.concat([h, pcm]);
}
const toWav = (b64, mime, rate) => {
  const bytes = Buffer.from(b64, "base64");
  if (bytes.subarray(0, 4).toString() === "RIFF") return bytes;
  return wav(bytes, Number(/rate=(\d+)/i.exec(mime ?? "")?.[1] ?? rate ?? 24000));
};

async function post(url, key, body) {
  const ctrl = AbortSignal.timeout(600_000);
  const r = await fetch(url, { method: "POST", signal: ctrl, headers: { "x-goog-api-key": key, "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const t = await r.text();
  if (!r.ok) throw Object.assign(new Error(`HTTP ${r.status}: ${t.slice(0, 400)}`), { status: r.status });
  return JSON.parse(t);
}

async function synth(model, key, voice, style, language, text) {
  if (!isLegacy(model)) {
    const speech = { voice };
    if (language) speech.language = language;
    const j = await post(`${BASE}/interactions`, key, {
      model,
      input: [{ type: "text", text, annotations: [{ type: "speech_metadata", style }] }],
      response_format: { type: "audio", mime_type: "audio/wav" },
      generation_config: { speech_config: [speech] },
    });
    const a = (j.steps ?? []).filter((s) => s.type === "model_output").flatMap((s) => s.content ?? []).reverse().find((c) => c.type === "audio" && c.data);
    if (!a) throw new Error("в ответе нет аудио");
    return toWav(a.data, a.mime_type, a.sample_rate);
  }
  const j = await post(`${BASE}/models/${model}:generateContent`, key, {
    contents: [{ parts: [{ text: `${style}\n\n${text}` }] }],
    generationConfig: { responseModalities: ["AUDIO"], speechConfig: { voiceConfig: { prebuiltVoiceConfig: { voiceName: voice } } } },
  });
  const p = j.candidates?.[0]?.content?.parts?.find((x) => x.inlineData?.data)?.inlineData;
  if (!p) throw new Error("в ответе нет аудио");
  return toWav(p.data, p.mimeType, 24000);
}

mkdirSync(path.join(dir, "out"), { recursive: true });
const report = [];
let n = 0;
// Выпуск со сценами → по одному заданию на персонажа; запись старого вида { id, text } идёт как есть.
const jobs = texts.flatMap((ep) => {
  if (!ep.scenes) return [ep];
  const speakerOf = (s) => s.speaker ?? "main";
  return [...new Set(ep.scenes.map(speakerOf))].map((sp) => {
    const who = SPEAKERS[sp];
    if (!who) throw new Error(`Выпуск ${ep.id}: неизвестный персонаж «${sp}» (есть: ${Object.keys(SPEAKERS).join(", ")})`);
    const own = ep.scenes.filter((s) => speakerOf(s) === sp);
    const notes = own.map((s, i) => (s.emotion ? `Paragraph ${i + 1}: ${s.emotion}.` : "")).filter(Boolean).join(" ");
    const base = ep.styles?.[sp] ?? who.style;
    // Указания режиссёра вслух не читаются: это напоминание добавляется к любому стилю, где его нет.
    const only = "Read only the provided script.";
    const style = [base, notes && `Emotion by paragraph. ${notes}`, !base.includes(only) && only].filter(Boolean).join(" ");
    return {
      id: `${ep.id}-${sp}`,
      voice: who.voice,
      style,
      text: own.map((s) => s.text.trim()).join("\n\n"),
    };
  });
});
for (const { id, text, model: own, style: ownStyle, voice: ownVoice, language: ownLang } of jobs) {
  if (n++) await new Promise((r) => setTimeout(r, 22_000)); // не больше ~3 запросов в минуту
  const voice = ownVoice ?? VOICE, style = ownStyle ?? STYLE;
  let done = false;
  attempts: for (const model of own ? [own] : models) {
    for (const [ki, key] of [...keys.entries()].slice(n % keys.length).concat([...keys.entries()].slice(0, n % keys.length))) {
      for (const language of isLegacy(model) ? [null] : [ownLang ?? "ru", null]) {
        const label = `${id} · ${voice} · ${model} · ключ ${ki + 1} · язык ${language ?? "авто"}`;
        try {
          const audio = await synth(model, key, voice, style, language, text);
          const file = path.join(dir, "out", `${id}.wav`);
          writeFileSync(file, audio);
          console.log(`OK ${label} → ${path.basename(file)} (${audio.length} байт)`);
          report.push({ id, voice, model, key: ki + 1, language: language ?? "auto", bytes: audio.length });
          done = true;
          break attempts;
        } catch (e) {
          const msg = String(e.message).split(key).join("***");
          console.warn(`× ${label}: ${msg}`);
          if (e.status === 400 && language) continue; // язык не принят — пробуем без него
          if (e.status === 401 || e.status === 403) break; // ключ не подходит — следующий
          break; // 429/404/5xx — следующий ключ или модель
        }
      }
    }
  }
  if (!done) report.push({ id, voice, error: "модель не ответила (квота или сбой)" });
}
writeFileSync(path.join(dir, "out", "report.json"), JSON.stringify(report, null, 2));
if (report.some((r) => !r.bytes)) process.exit(1);
