// @ts-check
// short-publish: готовые Shorts → YouTube отложенной публикацией (private + publishAt), список
// запланированного и перенос времени. Делает только то, что перечислено в short-publish/job.json.
//
// Запуск (workflow short-publish.yml):  cd video-studio && npx tsx ../short-publish/run.mjs
// Ключи — только из окружения: YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN. В лог и в отчёт
// попадают лишь имена секретов и «есть/нет».
//
// Почему .mjs, а не .ts: корневой tsconfig.json берёт в проверку типов Next.js все **/*.ts и
// **/*.mts (кроме video-studio) — как и short-voice/tts.mjs, этот файл в неё не попадает.
// Импорты из video-studio — с расширением .ts: tsx читает их как есть.
//
// Всё, что ходит в YouTube, — код самого репозитория (тот же, что у workflow youtube-fill):
// токен — youtubeAuth() и accessToken(), список роликов и videos.update — youtube-fill.ts, загрузка —
// uploadToYoutube() (resumable, частями по 8 МБ), причины отказов — explainApiError(). Из панели
// (panel/lib/youtube.ts) ничего не импортируем: у panel/package.json нет "type": "module", а
// смешивать два вида модулей в одном запуске незачем — тело переноса времени повторено здесь.

import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { formatLocal, isoNoMs, upcomingSlots } from "../video-studio/src/pipeline/channel.ts";
import { accessToken, explainApiError } from "../video-studio/src/pipeline/google-api.ts";
import { applyUpdate, listChannel } from "../video-studio/src/pipeline/youtube-fill.ts";
import { uploadToYoutube, youtubeAuth } from "../video-studio/src/pipeline/youtube.ts";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const OUT = path.join(HERE, "out");
const JOB_FILE = process.env.SHORT_PUBLISH_JOB?.trim() || path.join(HERE, "job.json");
const STATE_FILE = path.join(OUT, "state.json");
const API = "https://www.googleapis.com/youtube/v3";

const ACTIONS = ["whoami", "list", "upload", "move", "fill"];
const MUTATING = ["upload", "move", "fill"];
const MIN_LEAD_MS = 15 * 60_000; // до выхода — не меньше 15 минут: YouTube ещё обрабатывает файл
const POLL_TRIES = 8; // после загрузки: до 8 × 15 с
const POLL_PAUSE_MS = Number(process.env.SHORT_PUBLISH_POLL_MS ?? 15_000);

class Fatal extends Error {}

/** @param {unknown} e */
const msg = (e) => (e instanceof Error ? e.message : String(e));
/** @param {number} ms */
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
/** @param {string} m */
const log = (m) => console.log(m);
/** @param {string} id */
const shortsUrl = (id) => `https://youtube.com/shorts/${id}`;
/** @param {string} id */
const studioUrl = (id) => `https://studio.youtube.com/video/${id}/edit`;
/** @param {string | null | undefined} a @param {string | null | undefined} b */
const sameMinute = (a, b) => Boolean(a && b) && Math.floor(Date.parse(String(a)) / 60_000) === Math.floor(Date.parse(String(b)) / 60_000);
/** @param {string} s */
const norm = (s) => s.normalize("NFC").trim().toLowerCase();

// ---------- задание ----------

/** @returns {any} */
function readJob() {
  if (!fs.existsSync(JOB_FILE)) throw new Fatal(`нет файла задания ${path.relative(process.cwd(), JOB_FILE)}`);
  let job;
  try {
    job = JSON.parse(fs.readFileSync(JOB_FILE, "utf8"));
  } catch (e) {
    throw new Fatal(`job.json — не JSON (${msg(e)})`);
  }
  if (typeof job?.id !== "string" || !/^[\w.-]{1,64}$/.test(job.id)) throw new Fatal("job.id — строка из латиницы, цифр, «.», «_», «-» (до 64 знаков)");
  if (!Array.isArray(job.actions) || !job.actions.length) throw new Fatal(`job.actions — список из: ${ACTIONS.join(", ")}`);
  for (const a of job.actions) if (!ACTIONS.includes(a)) throw new Fatal(`job.actions: неизвестное действие «${a}» (бывает: ${ACTIONS.join(", ")})`);
  for (const k of ["uploads", "moves", "fills"]) if (job[k] !== undefined && !Array.isArray(job[k])) throw new Fatal(`job.${k} должен быть списком`);
  return job;
}

// ---------- состояние между запусками (ветка claude/short-publish-out → short-publish/out) ----------

/** @returns {{ uploads: Record<string, any> }} */
function readState() {
  try {
    const s = JSON.parse(fs.readFileSync(STATE_FILE, "utf8"));
    return { uploads: s && typeof s.uploads === "object" && s.uploads ? s.uploads : {} };
  } catch {
    return { uploads: {} };
  }
}

/** @param {string} file @param {unknown} data */
function writeJson(file, data) {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, `${JSON.stringify(data, null, 2)}\n`);
}

// ---------- YouTube ----------

/** Ключ канала: OAuth2-клиент репозитория (youtubeAuth) с пределом 30 с на обмен токена.
 *  Создаётся в main() — после выбора секрета. @type {import("../video-studio/src/pipeline/google-api.ts").Auth} */
let auth = { getAccessToken: async () => ({ token: null }) };

function makeAuth() {
  const oauth = youtubeAuth(); // читает YT_CLIENT_ID / YT_CLIENT_SECRET / YT_REFRESH_TOKEN
  return {
    getAccessToken: () =>
      Promise.race([
        oauth.getAccessToken(),
        new Promise((_, reject) => setTimeout(() => reject(new Error("обмен токена не ответил за 30 с")), 30_000).unref()),
      ]),
  };
}

/** Запрос к Data API: таймаут 30 с, до трёх попыток при обрыве связи и 5xx/429 (GET и videos.update
 *  с тем же телом повторять безопасно). @param {"GET" | "PUT"} method @param {string} pathAndQuery @param {unknown} [body] @returns {Promise<any>} */
async function yt(method, pathAndQuery, body) {
  for (let attempt = 1; ; attempt++) {
    const token = await accessToken(auth); // сам объясняет invalid_grant / invalid_client
    let res;
    try {
      res = await fetch(`${API}/${pathAndQuery}`, {
        method,
        headers: { Authorization: `Bearer ${token}`, ...(body ? { "Content-Type": "application/json; charset=UTF-8" } : {}) },
        body: body ? JSON.stringify(body) : undefined,
        signal: AbortSignal.timeout(30_000),
      });
    } catch (e) {
      if (attempt >= 3) throw new Error(`YouTube: нет связи (${msg(e)})`);
      await sleep(attempt * 5000);
      continue;
    }
    const text = await res.text();
    if (res.ok) return text ? JSON.parse(text) : {};
    if ((res.status === 429 || res.status >= 500) && attempt < 3) {
      await sleep(attempt * 5000);
      continue;
    }
    throw new Error(`YouTube: ${explainApiError(res.status, text)}`);
  }
}

/** Тело videos.update?part=status для переноса времени — как rescheduleBody в panel/lib/youtube.ts:
 *  изменяемые поля status, которых нет в запросе, YouTube сбрасывает к умолчаниям, поэтому все текущие
 *  переносятся, меняется только publishAt. Часть snippet не отправляется — тексты не затрагиваются.
 *  @param {string} videoId @param {any} s @param {string} publishAt */
const rescheduleBody = (videoId, s, publishAt) => ({
  id: videoId,
  status: {
    privacyStatus: "private",
    publishAt,
    selfDeclaredMadeForKids: s.selfDeclaredMadeForKids ?? s.madeForKids ?? false,
    containsSyntheticMedia: s.containsSyntheticMedia ?? true,
    embeddable: s.embeddable ?? true,
    license: s.license ?? "youtube",
    publicStatsViewable: s.publicStatsViewable ?? true,
  },
});

let maxVideos = 200; // сколько свежих загрузок канала просматривать (job.maxVideos, до 500)
/** @type {{ videos: import("../video-studio/src/pipeline/youtube-fill.ts").ChannelVideo[], search: boolean } | null} */
let listing = null;

/** Загрузки канала (свежие, до maxVideos). search: true — ещё и поиск по своим роликам (100 единиц квоты):
 *  только что загруженное видео в плейлисте «Загрузки» появляется с задержкой.
 *  @param {{ search?: boolean, fresh?: boolean }} [opts] */
async function channelVideos(opts = {}) {
  const search = opts.search === true;
  if (!listing || opts.fresh || (search && !listing.search)) {
    const r = await listChannel({ auth, log: (m) => log(`  ${m}`) }, maxVideos, { search });
    listing = { videos: r.videos, search };
  }
  return listing.videos;
}

/** @param {import("../video-studio/src/pipeline/youtube-fill.ts").ChannelVideo} v @param {number} now */
const isScheduled = (v, now) => v.privacyStatus === "private" && Boolean(v.publishAt) && Date.parse(String(v.publishAt)) > now;

// ---------- основной ход ----------

async function main() {
  const startedAt = new Date();
  /** @type {any} */
  const report = {
    jobId: null,
    dryRun: false,
    startedAt: startedAt.toISOString(),
    finishedAt: null,
    ok: false,
    error: null,
    run: process.env.GITHUB_RUN_ID ? `${process.env.GITHUB_SERVER_URL}/${process.env.GITHUB_REPOSITORY}/actions/runs/${process.env.GITHUB_RUN_ID}` : null,
    commit: process.env.GITHUB_SHA ?? null,
    actions: [],
    // Только «есть/нет»: какие секреты дошли до запуска. Значения нигде не печатаются.
    secretsPresent: Object.fromEntries(["YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN", "YT_REFRESH_TOKEN_EN"].map((k) => [k, Boolean(process.env[k]?.trim())])),
    tokenEnv: "YT_REFRESH_TOKEN",
    channel: null,
    list: null,
    uploads: [],
    moves: [],
    fills: [],
    warnings: [],
  };
  const state = readState();
  const flush = () => {
    writeJson(STATE_FILE, state);
    writeJson(path.join(OUT, "report.json"), report);
    fs.writeFileSync(path.join(OUT, "report.md"), reportMd(report));
  };
  let failed = false;

  try {
    const job = readJob();
    report.jobId = job.id;
    report.actions = job.actions;
    report.dryRun = job.dryRun === true;
    const dry = report.dryRun;
    const tz = typeof job.timezone === "string" && job.timezone.trim() ? job.timezone.trim() : "Europe/Moscow";
    /** @param {string | null | undefined} iso */
    const local = (iso) => (iso && Number.isFinite(Date.parse(iso)) ? formatLocal(new Date(iso), tz) : null);
    const wants = (/** @type {string} */ a) => job.actions.includes(a);
    const mutating = job.actions.some((/** @type {string} */ a) => MUTATING.includes(a));

    // Другой канал — другой refresh token того же OAuth-клиента. Имя секрета — в задании,
    // значение — только в окружении. Сейчас в workflow есть один: YT_REFRESH_TOKEN.
    const tokenEnv = typeof job.refreshTokenEnv === "string" ? job.refreshTokenEnv : "YT_REFRESH_TOKEN";
    if (!/^YT_REFRESH_TOKEN(_[A-Z0-9]+)?$/.test(tokenEnv)) throw new Fatal(`job.refreshTokenEnv: «${tokenEnv}» — ждём YT_REFRESH_TOKEN или YT_REFRESH_TOKEN_<ИМЯ>`);
    report.tokenEnv = tokenEnv;
    const missing = ["YT_CLIENT_ID", "YT_CLIENT_SECRET", tokenEnv].filter((k) => !process.env[k]?.trim());
    if (missing.length) throw new Fatal(`не заданы секреты: ${missing.join(", ")} (Settings → Secrets and variables → Actions; в workflow они передаются в env шага)`);
    if (tokenEnv !== "YT_REFRESH_TOKEN") process.env.YT_REFRESH_TOKEN = process.env[tokenEnv]; // youtubeAuth() читает это имя
    auth = makeAuth();

    if (Number.isInteger(job.maxVideos) && job.maxVideos >= 50 && job.maxVideos <= 500) maxVideos = job.maxVideos;
    // Задание с изменениями не должно сработать ещё раз через неделю от постороннего пуша в short-publish/.
    if (mutating && job.notAfter !== undefined) {
      const until = Date.parse(String(job.notAfter));
      if (!Number.isFinite(until)) throw new Fatal(`job.notAfter «${job.notAfter}» — не дата ISO 8601`);
      if (Date.now() > until) throw new Fatal(`задание ${job.id} просрочено (notAfter ${job.notAfter}) — ничего не меняем; для нового запуска обновите notAfter`);
    }
    if (mutating && !job.expectChannelId && !job.expectChannelTitle) {
      throw new Fatal("для upload / move / fill в задании нужен expectChannelTitle или expectChannelId — без проверки канала ничего не меняем");
    }

    // ---- whoami: чей это ключ. Перед любым изменением выполняется всегда. ----
    /** @type {{ id: string, title: string, handle: string | null } | null} */
    let me = null;
    const whoami = async () => {
      if (me) return me;
      const r = await yt("GET", "channels?part=snippet,statistics&mine=true");
      const items = Array.isArray(r.items) ? r.items : [];
      if (!items.length) throw new Fatal("у аккаунта этого ключа нет канала YouTube");
      if (items.length > 1) report.warnings.push(`channels.list mine=true вернул ${items.length} каналов — берём первый`);
      const c = items[0];
      me = { id: String(c.id), title: String(c.snippet?.title ?? ""), handle: c.snippet?.customUrl ? String(c.snippet.customUrl) : null };
      report.channel = {
        ...me,
        url: `https://www.youtube.com/channel/${me.id}`,
        videoCount: Number(c.statistics?.videoCount ?? NaN) || null,
        subscriberCount: c.statistics?.hiddenSubscriberCount ? null : Number(c.statistics?.subscriberCount ?? NaN) || null,
      };
      log(`канал ключа: «${me.title}» ${me.handle ?? ""} (${me.id})`);
      const wrong = [];
      if (job.expectChannelId && String(job.expectChannelId).trim() !== me.id) wrong.push(`id ${me.id}, а ждали ${job.expectChannelId}`);
      if (job.expectChannelTitle && norm(String(job.expectChannelTitle)) !== norm(me.title)) wrong.push(`название «${me.title}», а ждали «${job.expectChannelTitle}»`);
      if (job.expectHandle && norm(String(job.expectHandle)).replace(/^@/, "") !== norm(me.handle ?? "").replace(/^@/, "")) wrong.push(`адрес ${me.handle ?? "—"}, а ждали ${job.expectHandle}`);
      if (wrong.length) throw new Fatal(`ключ ${tokenEnv} — от другого канала: ${wrong.join("; ")}. Ничего не делаем.`);
      return me;
    };

    // ---- list ----
    const doList = async (search = job.listSearch === true) => {
      const now = Date.now();
      const videos = await channelVideos({ search, fresh: true });
      /** @param {import("../video-studio/src/pipeline/youtube-fill.ts").ChannelVideo} v */
      const view = (v) => ({
        videoId: v.videoId,
        title: v.title,
        link: shortsUrl(v.videoId),
        studio: studioUrl(v.videoId),
        privacyStatus: v.privacyStatus,
        uploadStatus: v.uploadStatus,
        publishAt: v.publishAt,
        publishAtLocal: local(v.publishAt),
        publishedAt: v.publishedAt ?? null, // у вышедшего — время выхода, у приватного — загрузки
        publishedAtLocal: local(v.publishedAt),
        durationSec: v.durationSec,
        fileName: v.fileName,
      });
      const byTime = (/** @type {string | null | undefined} */ a, /** @type {string | null | undefined} */ b) => Date.parse(a ?? "") - Date.parse(b ?? "");
      const scheduled = videos.filter((v) => isScheduled(v, now)).sort((a, b) => byTime(a.publishAt, b.publishAt));
      const recentPublic = videos.filter((v) => v.privacyStatus === "public").sort((a, b) => byTime(b.publishedAt, a.publishedAt)).slice(0, 15);
      // Приватные без времени выхода: черновики, загруженные в Studio руками, и ролики, которые YouTube
      // запер после загрузки через API непроверенным проектом.
      const drafts = videos.filter((v) => v.privacyStatus !== "public" && !isScheduled(v, now)).sort((a, b) => byTime(b.publishedAt, a.publishedAt)).slice(0, 15);
      /** @type {{ publishAt: string, local: string }[]} */
      let freeSlots = [];
      try {
        const ch = JSON.parse(fs.readFileSync(path.join(HERE, "..", "video-studio", "channel.json"), "utf8"));
        const schedule = { perDay: Number(ch.schedule.perDay), publishTimesLocal: ch.schedule.publishTimesLocal, timezone: String(ch.schedule.timezone) };
        freeSlots = upcomingSlots(schedule, 9, { from: new Date(now), taken: scheduled.map((v) => String(v.publishAt)) }).map((d) => ({ publishAt: isoNoMs(d), local: formatLocal(d, schedule.timezone) }));
      } catch (e) {
        report.warnings.push(`свободные слоты не посчитаны (${msg(e)})`);
      }
      report.list = { at: new Date(now).toISOString(), timezone: tz, totalSeen: videos.length, scheduled: scheduled.map(view), recentPublic: recentPublic.map(view), drafts: drafts.map(view), freeSlots };
      log(`на канале видно ${videos.length} видео; запланировано ${scheduled.length}`);
    };

    // ---- upload ----
    const doUploads = async () => {
      const list = Array.isArray(job.uploads) ? job.uploads : [];
      if (!list.length) throw new Fatal("действие upload: в задании нет job.uploads");
      let stop = "";
      for (const [index, u] of list.entries()) {
        /** @type {any} */
        const row = { index, file: u?.file ?? null, title: u?.title ?? null, result: "", note: null };
        report.uploads.push(row);
        if (stop) {
          row.result = "skipped";
          row.note = stop;
          continue;
        }
        try {
          await uploadOne(u, row);
          if (row.halt) stop = `${row.halt} — остальные не загружаем`;
        } catch (e) {
          row.result = "error";
          row.note = msg(e);
          failed = true;
          stop = "предыдущая загрузка закончилась ошибкой — остальные не загружаем";
        }
        flush();
      }
    };

    /** @param {any} u @param {any} row */
    const uploadOne = async (u, row) => {
      // -- проверки задания --
      if (typeof u?.file !== "string" || !u.file.trim()) throw new Error("нет поля file");
      // Путь — от папки short-publish/; файл может лежать и в другой папке репозитория ("../shorts/…").
      const repoRoot = path.resolve(HERE, "..");
      const file = path.resolve(HERE, u.file);
      if (!file.startsWith(repoRoot + path.sep)) throw new Error("file должен лежать внутри репозитория");
      if (!fs.existsSync(file) || !fs.statSync(file).isFile()) throw new Error(`файл не найден: ${u.file}`);
      const title = typeof u.title === "string" ? u.title.trim() : "";
      const description = typeof u.description === "string" ? u.description : "";
      const tags = Array.isArray(u.tags) ? u.tags.map(String) : [];
      if (!title || title.length > 100) throw new Error("title пустой или длиннее 100 символов");
      if (/[<>]/.test(title + description)) throw new Error("YouTube не принимает «<» и «>» в названии и описании");
      if (Buffer.byteLength(description) > 5000) throw new Error("description больше 5000 байт (у кириллицы 2 байта на букву)");
      if (tags.join(",").length > 480) throw new Error("tags: суммарно больше ~500 символов");
      const categoryId = String(u.categoryId ?? "27"); // 27 — «Образование»
      if (!/^\d+$/.test(categoryId)) throw new Error('categoryId — номер категории YouTube, например "27"');
      const language = typeof u.language === "string" && u.language.trim() ? u.language.trim() : "";
      if (!language) throw new Error('нет language (например "ru" или "en")');
      /** @type {"private" | "unlisted" | "public"} */
      let privacy = "private";
      /** @type {string | null} */
      let publishAt = null;
      if (u.publishAt !== undefined && u.publishAt !== null) {
        const ms = Date.parse(String(u.publishAt));
        if (!Number.isFinite(ms)) throw new Error(`publishAt «${u.publishAt}» — не дата ISO 8601 (пример: 2027-01-02T12:00:00+03:00)`);
        if (ms < Date.now() + MIN_LEAD_MS) throw new Error(`publishAt ${u.publishAt} уже прошло или наступит раньше чем через 15 минут`);
        if (u.privacy !== undefined && u.privacy !== "private") throw new Error("publishAt работает только с privacy = private — уберите одно из двух");
        publishAt = isoNoMs(new Date(ms));
      } else if (u.privacy === "private" || u.privacy === "unlisted" || u.privacy === "public") {
        privacy = u.privacy; // без времени сразу открытым — только если так прямо написано в задании
      } else if (u.privacy !== undefined) {
        throw new Error("privacy: private | unlisted | public");
      }
      const head = Buffer.alloc(12);
      const fd = fs.openSync(file, "r");
      try {
        fs.readSync(fd, head, 0, 12, 0);
      } finally {
        fs.closeSync(fd);
      }
      if (head.toString("latin1", 4, 8) !== "ftyp") throw new Error(`${u.file} не похож на MP4 (нет блока ftyp)`);
      const sha256 = crypto.createHash("sha256").update(fs.readFileSync(file)).digest("hex");
      Object.assign(row, { title, bytes: fs.statSync(file).size, sha256, privacy, publishAt, publishAtLocal: local(publishAt) });

      // -- защита от второй загрузки --
      const before = state.uploads[sha256];
      if (before?.status === "uploaded" && before.videoId && u.force !== true) {
        Object.assign(row, { result: "already-uploaded", videoId: before.videoId, link: shortsUrl(before.videoId), studio: studioUrl(before.videoId) });
        row.note = `этот файл уже загружен заданием ${before.jobId} (${before.at}); повторить — "force": true у записи`;
        return;
      }
      const now = Date.now();
      const videos = await channelVideos({ search: true, fresh: true });
      const twin = videos.find((v) => norm(v.title) === norm(title));
      if (twin) {
        Object.assign(row, { result: "duplicate", videoId: twin.videoId, link: shortsUrl(twin.videoId), studio: studioUrl(twin.videoId) });
        row.note = `на канале уже есть видео с таким названием: ${twin.privacyStatus}${twin.publishAt ? `, выход ${local(twin.publishAt)}` : ""}`;
        return;
      }
      if (before?.status === "uploading" && u.force !== true) {
        row.result = "needs-check";
        row.note = `прошлая попытка (${before.jobId}, ${before.at}) оборвалась на загрузке, а ролика с таким названием на канале не видно. Проверьте «Контент» в Studio; если его там нет — повторите с "force": true`;
        failed = true;
        return;
      }
      if (publishAt && u.allowSameSlot !== true) {
        const busy = videos.find((v) => isScheduled(v, now) && sameMinute(v.publishAt, publishAt));
        if (busy) {
          row.result = "slot-taken";
          row.note = `на ${local(publishAt)} уже стоит «${busy.title}» (${busy.videoId}) — сначала перенесите его (move) или поставьте "allowSameSlot": true`;
          failed = true;
          return;
        }
      }
      if (dry) {
        row.result = "would-upload";
        return;
      }

      // -- загрузка --
      state.uploads[sha256] = { status: "uploading", jobId: job.id, file: u.file, title, at: new Date().toISOString() };
      flush(); // отметка до запроса: если запуск оборвётся, второй раз вслепую не загрузим
      const r = await uploadToYoutube({
        videoFile: file,
        thumbnailFile: null, // у Shorts обложка — кадр из ролика
        meta: { title, description, tags, categoryId, defaultLanguage: language, containsSyntheticMedia: true },
        privacy,
        publishAt,
        notifySubscribers: u.notifySubscribers !== false,
        auth,
        log,
      });
      state.uploads[sha256] = { status: "uploaded", jobId: job.id, file: u.file, title, videoId: r.videoId, publishAt, at: new Date().toISOString() };
      Object.assign(row, { result: "uploaded", videoId: r.videoId, link: shortsUrl(r.videoId), studio: r.studioUrl });
      flush();
      listing = null;

      // -- что YouTube с ним сделал: статус обработки и осталось ли время выхода --
      let seen = null;
      for (let i = 0; i < POLL_TRIES; i++) {
        try {
          const v = (await yt("GET", `videos?part=status,processingDetails,contentDetails&id=${encodeURIComponent(r.videoId)}`)).items?.[0];
          if (v) {
            seen = {
              uploadStatus: v.status?.uploadStatus ?? null,
              privacyStatus: v.status?.privacyStatus ?? null,
              publishAt: v.status?.publishAt ?? null,
              failureReason: v.status?.failureReason ?? null,
              rejectionReason: v.status?.rejectionReason ?? null,
              processingStatus: v.processingDetails?.processingStatus ?? null,
              duration: v.contentDetails?.duration ?? null,
            };
            if (seen.uploadStatus && seen.uploadStatus !== "uploaded") break; // processed | failed | rejected
          }
        } catch (e) {
          row.pollError = msg(e);
        }
        if (i < POLL_TRIES - 1) await sleep(POLL_PAUSE_MS);
      }
      row.youtube = seen;
      if (!seen) {
        failed = true;
        row.halt = "после загрузки не удалось прочитать статус ролика";
        row.note = `ролик загружен, но его статус прочитать не удалось (${row.pollError ?? "YouTube его ещё не показывает"}) — проверьте в Studio и запустите list`;
      } else if (seen.uploadStatus === "failed" || seen.uploadStatus === "rejected") {
        failed = true;
        row.halt = "YouTube не принял предыдущий файл";
        row.note = `YouTube не принял файл: ${seen.failureReason ?? seen.rejectionReason ?? seen.uploadStatus}`;
      } else if (publishAt) {
        row.publishAtConfirmed = sameMinute(seen.publishAt, publishAt);
        if (!row.publishAtConfirmed) {
          // Так YouTube поступает с загрузками через API из проекта Google без аудита (docs/youtube-setup.md,
          // «Важно: проверка проекта Google»): ролик остаётся приватным, расписание не срабатывает.
          row.locked = true;
          row.halt = "предыдущий ролик YouTube не поставил в расписание";
          failed = true;
          row.note = "YouTube не оставил время выхода: ролик приватный и сам не выйдет. Откройте его в Studio — если там «Запланировать» недоступно (заперт), удалите его, загрузите файл в Studio руками и поставьте тексты и время действием fill.";
        }
      }
    };

    // ---- move: только время выхода, только у приватного запланированного ролика своего канала ----
    const doMoves = async () => {
      const list = Array.isArray(job.moves) ? job.moves : [];
      if (!list.length) throw new Fatal("действие move: в задании нет job.moves");
      const mine = await whoami();
      for (const m of list) {
        if (typeof m?.videoId !== "string" || !/^[\w-]{6,20}$/.test(m.videoId)) throw new Fatal(`move: неверный videoId «${m?.videoId}»`);
        if (!Number.isFinite(Date.parse(String(m.publishAt)))) throw new Fatal(`move ${m.videoId}: publishAt «${m.publishAt}» — не дата ISO 8601`);
      }
      const r = await yt("GET", `videos?part=snippet,status&id=${list.map((/** @type {any} */ m) => encodeURIComponent(m.videoId)).join(",")}`);
      const byId = new Map((Array.isArray(r.items) ? r.items : []).map((/** @type {any} */ v) => [String(v.id), v]));
      let stop = false;
      for (const m of list) {
        const to = isoNoMs(new Date(Date.parse(String(m.publishAt))));
        /** @type {any} */
        const row = { videoId: m.videoId, title: null, from: null, fromLocal: null, to, toLocal: local(to), result: "", note: null };
        report.moves.push(row);
        const v = byId.get(m.videoId);
        row.title = v?.snippet?.title ?? null;
        row.from = v?.status?.publishAt ?? null;
        row.fromLocal = local(row.from);
        if (stop) {
          row.result = "skipped";
          row.note = "предыдущий перенос не удался";
        } else if (!v) {
          row.result = "not-found";
          row.note = "YouTube не вернул такой ролик";
          failed = true;
        } else if (v.snippet?.channelId !== mine.id) {
          row.result = "foreign";
          row.note = "ролик с другого канала — не трогаем";
          failed = true;
        } else if (v.status?.privacyStatus !== "private" || !v.status?.publishAt || Date.parse(v.status.publishAt) <= Date.now()) {
          row.result = "not-scheduled";
          row.note = `переносим только приватный ролик с будущим временем выхода (сейчас: ${v.status?.privacyStatus ?? "?"}${v.status?.publishAt ? `, ${v.status.publishAt}` : ", времени нет"})`;
          failed = true;
        } else if (sameMinute(v.status.publishAt, to)) {
          row.result = "unchanged";
        } else if (Date.parse(to) < Date.now() + MIN_LEAD_MS) {
          row.result = "too-soon";
          row.note = "новое время уже прошло или наступит раньше чем через 15 минут";
          failed = true;
        } else if (dry) {
          row.result = "would-move";
        } else {
          try {
            const confirmed = (await yt("PUT", "videos?part=status", rescheduleBody(m.videoId, v.status, to))).status?.publishAt ?? null;
            row.confirmed = confirmed;
            if (sameMinute(confirmed, to)) row.result = "moved";
            else {
              row.result = "not-accepted";
              row.note = "YouTube не принял новое время — поставьте его в Studio вручную";
              failed = true;
              stop = true;
            }
          } catch (e) {
            row.result = "error";
            row.note = msg(e);
            failed = true;
            stop = true;
          }
          listing = null;
        }
        flush();
      }
      // Два ролика на одну минуту — предупреждение: так могло быть и до нас.
      if (!dry && report.moves.some((/** @type {any} */ x) => x.result === "moved")) {
        const now = Date.now();
        const scheduled = (await channelVideos({ fresh: true })).filter((v) => isScheduled(v, now));
        for (const a of scheduled) {
          const twin = scheduled.find((b) => b.videoId > a.videoId && sameMinute(a.publishAt, b.publishAt));
          if (twin) report.warnings.push(`на ${local(a.publishAt)} стоят два ролика: ${a.videoId} «${a.title}» и ${twin.videoId} «${twin.title}»`);
        }
      }
    };

    // ---- fill: ролик загружен в Studio руками — поставить тексты и время (videos.update) ----
    // Запасной путь, если загрузку через API YouTube запирает: так репозиторий и публикует сейчас
    // (docs/youtube-setup.md, «Загрузили ролики руками»).
    const doFills = async () => {
      const list = Array.isArray(job.fills) ? job.fills : [];
      if (!list.length) throw new Fatal("действие fill: в задании нет job.fills");
      const videos = await channelVideos({ search: true, fresh: true });
      for (const f of list) {
        /** @type {any} */
        const row = { videoId: f?.videoId ?? null, title: f?.title ?? null, result: "", note: null };
        report.fills.push(row);
        try {
          const v = videos.find((x) => x.videoId === f?.videoId);
          const title = typeof f?.title === "string" ? f.title.trim() : "";
          const description = typeof f?.description === "string" ? f.description : "";
          if (!v) throw new Error("такого ролика среди загрузок канала не видно (только что загруженный появляется через несколько минут)");
          if (!title || title.length > 100 || /[<>]/.test(title + description) || Buffer.byteLength(description) > 5000) throw new Error("title / description не проходят правила YouTube (≤ 100 символов, ≤ 5000 байт, без «<» и «>»)");
          if (typeof f.language !== "string" || !f.language.trim()) throw new Error('нет language (например "ru")');
          if (v.privacyStatus !== "private") throw new Error(`ролик уже ${v.privacyStatus} — заполняем только приватные`);
          if (["failed", "rejected", "deleted"].includes(v.uploadStatus ?? "")) throw new Error(`загрузка не удалась (${v.uploadStatus}) — загрузите файл заново`);
          if (v.durationSec === null) throw new Error("YouTube ещё принимает файл (длительности нет) — повторите через 5–10 минут");
          const now = Date.now();
          const kept = isScheduled(v, now) && f.reschedule !== true; // уже назначенное время не сдвигаем
          const ms = Date.parse(String(f.publishAt));
          if (!kept && (!Number.isFinite(ms) || ms < now + MIN_LEAD_MS)) throw new Error("publishAt — время ISO 8601 не раньше чем через 15 минут");
          const publishAt = kept ? String(v.publishAt) : isoNoMs(new Date(ms));
          const busy = kept ? null : videos.find((x) => x.videoId !== v.videoId && isScheduled(x, now) && sameMinute(x.publishAt, publishAt));
          if (busy && f.allowSameSlot !== true) throw new Error(`на ${local(publishAt)} уже стоит «${busy.title}» (${busy.videoId})`);
          Object.assign(row, { link: shortsUrl(v.videoId), studio: studioUrl(v.videoId), publishAt, publishAtLocal: local(publishAt), keptPublishAt: kept });
          if (dry) {
            row.result = "would-fill";
            continue;
          }
          const item = {
            id: "short",
            file: v.fileName ?? "",
            durationSec: v.durationSec,
            title,
            description,
            tags: Array.isArray(f.tags) ? f.tags.map(String) : [],
            categoryId: String(f.categoryId ?? "27"),
            defaultLanguage: f.language.trim(),
            containsSyntheticMedia: true,
          };
          /** @type {import("../video-studio/src/pipeline/youtube-fill.ts").PlannedUpdate} */
          const plan = { match: { item, video: v, by: "название" }, privacyStatus: "private", publishAt, keptPublishAt: kept, textsChanged: true, skip: false };
          const done = await applyUpdate({ auth, log }, plan);
          row.confirmed = done.publishAt;
          row.result = done.warning ? "texts-only" : "filled";
          row.note = done.warning;
          if (done.warning) failed = true;
          listing = null;
        } catch (e) {
          row.result = "error";
          row.note = msg(e);
          failed = true;
        }
        flush();
      }
    };

    // ---- действия по порядку из задания ----
    if (mutating) await whoami();
    for (const action of job.actions) {
      log(`\n== ${action}${dry && MUTATING.includes(action) ? " (dryRun: без изменений)" : ""} ==`);
      // Что-то уже не удалось — дальше ничего не меняем: например, перенос соседних роликов ради
      // слота не нужен, если сама загрузка не встала в расписание. В пробном запуске идём до конца.
      if (failed && !dry && MUTATING.includes(action)) {
        report.warnings.push(`действие ${action} пропущено: предыдущее действие закончилось с ошибкой`);
        continue;
      }
      if (action === "whoami") await whoami();
      else if (action === "list") await doList();
      else if (action === "upload") await doUploads();
      else if (action === "move") await doMoves();
      else if (action === "fill") await doFills();
      flush();
    }
    // После изменений — свежий список в отчёт, если его просили. После загрузки — с поиском:
    // новый ролик в плейлисте «Загрузки» появляется не сразу.
    if (wants("list") && !dry && mutating && job.actions.indexOf("list") < job.actions.length - 1) {
      await doList(job.listSearch === true || report.uploads.some((/** @type {any} */ u) => u.result === "uploaded"));
    }
  } catch (e) {
    failed = true;
    report.error = msg(e);
    console.error(`✖ ${report.error}`);
  } finally {
    report.ok = !failed;
    report.finishedAt = new Date().toISOString();
    flush();
    if (report.jobId) writeJson(path.join(OUT, "reports", `${report.jobId}.json`), report);
  }
  console.log(`\n${reportMd(report)}`);
  process.exitCode = failed ? 1 : 0;
}

// ---------- отчёт для человека ----------

/** @param {any} r */
function reportMd(r) {
  /** @param {unknown} s */
  const cell = (s) => String(s ?? "—").replace(/\|/g, "\\|").replace(/\s*\n\s*/g, " ");
  const out = [`# short-publish: ${r.jobId ?? "?"}${r.dryRun ? " (пробный запуск)" : ""}`, ""];
  out.push(`${r.ok ? "✔ Всё выполнено" : "✖ Есть ошибки"} · действия: ${(r.actions ?? []).join(", ") || "—"} · ${r.finishedAt ?? r.startedAt}`);
  if (r.run) out.push(`Запуск: ${r.run}`);
  if (r.error) out.push("", `**Ошибка:** ${r.error}`);
  out.push("", `Секреты (есть/нет): ${Object.entries(r.secretsPresent ?? {}).map(([k, v]) => `${k} — ${v ? "есть" : "нет"}`).join(", ")}. Ключ канала: ${r.tokenEnv}.`);
  if (r.channel) out.push("", `## Канал`, "", `«${r.channel.title}» ${r.channel.handle ?? ""} · ${r.channel.id} · ${r.channel.url}`);
  if (r.uploads?.length) {
    out.push("", "## Загрузка", "", "| Файл | Название | Итог | Выход | Ссылка | Примечание |", "|---|---|---|---|---|---|");
    for (const u of r.uploads) {
      const yt = u.youtube ? ` (${u.youtube.uploadStatus ?? "?"}${u.youtube.processingStatus ? `/${u.youtube.processingStatus}` : ""}${u.publishAt ? (u.publishAtConfirmed ? ", время подтверждено" : ", время НЕ подтверждено") : ""})` : "";
      out.push(`| ${cell(u.file)} | ${cell(u.title)} | ${cell(u.result)}${yt} | ${cell(u.publishAtLocal ?? u.privacy)} | ${cell(u.link)} | ${cell(u.note)} |`);
    }
  }
  if (r.moves?.length) {
    out.push("", "## Перенос", "", "| Ролик | Было | Стало | Итог | Примечание |", "|---|---|---|---|---|");
    for (const m of r.moves) out.push(`| ${cell(m.title ?? m.videoId)} (${m.videoId}) | ${cell(m.fromLocal)} | ${cell(m.toLocal)} | ${cell(m.result)} | ${cell(m.note)} |`);
  }
  if (r.fills?.length) {
    out.push("", "## Тексты и время (fill)", "", "| Ролик | Выход | Итог | Примечание |", "|---|---|---|---|");
    for (const f of r.fills) out.push(`| ${cell(f.title)} (${f.videoId}) | ${cell(f.publishAtLocal)} | ${cell(f.result)} | ${cell(f.note)} |`);
  }
  if (r.list) {
    /** @param {string} name @param {any[]} rows @param {(v: any) => unknown} when */
    const table = (name, rows, when) => {
      out.push("", `## ${name} (${rows.length})`, "");
      if (!rows.length) return void out.push("нет");
      out.push("| Когда | Название | id | Длит., с |", "|---|---|---|---|");
      for (const v of rows) out.push(`| ${cell(when(v))} | ${cell(v.title)} | ${v.videoId} | ${cell(v.durationSec)} |`);
    };
    table("Запланировано", r.list.scheduled, (v) => v.publishAtLocal);
    table("Последние вышедшие", r.list.recentPublic, (v) => v.publishedAtLocal);
    table("Приватные без времени выхода", r.list.drafts, (v) => `загружен ${v.publishedAtLocal ?? "?"}`);
    if (r.list.freeSlots?.length) out.push("", `Свободные слоты: ${r.list.freeSlots.map((/** @type {any} */ s) => `${s.local} = ${s.publishAt}`).join("; ")}`);
  }
  if (r.warnings?.length) out.push("", "## Предупреждения", "", ...r.warnings.map((/** @type {string} */ w) => `- ${w}`));
  return `${out.join("\n")}\n`;
}

main().catch((e) => {
  console.error(`✖ ${msg(e)}`);
  process.exitCode = 1;
});
