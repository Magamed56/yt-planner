# short-publish — что рискованно и что не проверено

Все ссылки — на `/home/user/yt-planner` (ветка `claude/short-voice`, читал на коммите 4d2bfea). В репозитории ничего не менялось, workflow не запускались, в YouTube запросов не было.

## 1. Главный риск: загрузку через API YouTube, по документам репозитория, запирает приватной

- `video-studio/docs/youtube-audit.md:3-5`: «Проект Google не проходил проверку, поэтому YouTube делает приватными все ролики, загруженные через API. Из-за этого ролики грузятся руками в Studio».
- `video-studio/docs/youtube-setup.md:199-201`: расписание из программы при этом не срабатывает; `:254-256`: «файлы грузятся в Studio руками… а тексты и время ставятся через API — для таких роликов расписание работает».
- Код ждёт именно этого: `src/pipeline/youtube.ts:244-247` (предупреждение, если ответ без `publishAt`), `src/cli/upload.ts:104-108`.
- Последняя правка этих документов в локальной истории — 18.10.2026 (клон неполный). Прошёл ли проект аудит после этого, в репозитории не видно. **Это надо спросить у владельца до первой загрузки.**
- Чего я не знаю: можно ли запертый ролик потом запланировать руками. `youtube-setup.md:203-206` говорит, что можно («Запланировать» в Studio). По правилам YouTube для проектов без аудита такой ролик обычно «Private (locked)» и видимость не меняется вовсе. Считайте худшим: загруженный так файл придётся удалить и загрузить заново руками.
- Что делает `run.mjs`: после загрузки читает `videos.list part=status` и сверяет `publishAt`. Нет времени → `locked: true`, запуск красный, остальные загрузки и следующие действия (move) не выполняются. Если YouTube время оставит, но ролик всё равно заперт — через API этого не видно: владельцу нужно глянуть в Studio, что там «Запланировано».
- Надёжный путь уже есть и он рабочий для этого канала: владелец загружает MP4 в Studio руками, действие `fill` ставит тексты и время (`job.fill.example.json`). Это тот же `videos.update`, что у панели и workflow youtube-fill.

## 2. Английский канал: ключа нет

- Во всех workflow только `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN` (`video-studio.yml:477-479, 536-538`, `video-studio-youtube-fill.yml:77-79`, `video-studio-check.yml:36-38`, `-captions.yml:112-114`, `-titles.yml:73-75`). Других имён с YouTube нет.
- `video-studio/README.md:407-408`: «Загрузки в эти каналы нет: у каждого канала свой ключ YouTube»; `:418-419`: `YT_REFRESH_TOKEN_EN` назван только как пример на будущее. `channels/en.json:33`: «Грузит человек руками в Studio».
- «What If Daily» в репозитории не встречается ни разу. Английский канал там — «Gist in a Minute», @GistinaMinute (`channels/en.json:2-3`). Какой из них имеет в виду владелец — вопрос к нему.
- Workflow передаёт `YT_REFRESH_TOKEN_EN` (пустой, если секрета нет), а отчёт пишет «есть/нет» по каждому имени — первый же пробный запуск покажет это наверняка. Если секрет появится: `"refreshTokenEnv": "YT_REFRESH_TOKEN_EN"` в задании и `expectChannelTitle` английского канала. Одно задание — один канал.
- С ключом русского канала английский ролик уйдёт на «Суть за минуту». Не делать.

## 3. Что проверено, а что нет

Проверено здесь:
- Типы: `tsc --noEmit` с `checkJs` по `run.mjs` вместе с исходниками репозитория — 0 ошибок. Оговорки: глобальный TypeScript 6.0.3 (в проекте 5.9.3), `googleapis` подменён заглушкой `any`, `@types/node` взят из `/opt/node-tools`. `node_modules` в репозитории нет, `npm install` не запускался.
- Работа: `run.mjs` прогнан на поддельном YouTube (подменённый `fetch`, заглушка `googleapis`, расширения `.ts` — хуком Node 22, без tsx). Сценарии: пробный взгляд; upload + move; повтор того же задания (ничего не загружает, переносы `unchanged`); потерянные отметки (ловит по названию); чужой канал (стоп до любых действий); «запертая» загрузка (второй ролик и move пропущены); занятый слот; перенос вышедшего и несуществующего ролика; fill; dryRun; нет секрета; просроченный `notAfter`.

Не проверено (нужен настоящий запуск):
1. **tsx с файлом `.mjs`, который импортирует `.ts` по явному расширению.** Должно работать, но здесь tsx не установлен. Проверяется первым пробным запуском (whoami + list): он грузит все четыре модуля, включая `googleapis`. Если упадёт на импорте — переименовать в `run.mts` нельзя (см. п. 5), проще положить рядом `short-publish/package.json` с `{"type":"module","private":true}` и убрать `.ts` из путей импорта.
2. Настоящий обмен токена (`youtubeAuth()` из `src/pipeline/youtube.ts:75-81`, googleapis) — тот же, что у workflow youtube-fill.
3. Настоящая resumable-загрузка `uploadToYoutube()` — в тесте сессия и один PUT, без обрывов.
4. Шаги workflow с веткой `claude/short-publish-out` (чтение через `git ls-remote --exit-code`, пуш) — YAML разобран, сами команды не запускались. Техника та же, что в `short-voice.yml`.
5. Что YouTube реально вернёт в `status.publishAt` и `processingDetails` после загрузки.

## 4. Сигнатуры, на которые опирается `run.mjs`

| Что | Откуда | Как вызывается |
|---|---|---|
| `youtubeAuth()` | `src/pipeline/youtube.ts:75` | без аргументов, читает `YT_*` из окружения; обёрнут таймаутом 30 с |
| `accessToken(auth)`, `explainApiError(status, body)` | `src/pipeline/google-api.ts:11, 73` | перед каждым запросом; текст ошибки |
| `uploadToYoutube({ videoFile, thumbnailFile: null, meta, privacy, publishAt, notifySubscribers, auth, log })` | `src/pipeline/youtube.ts:97` (`UploadInput` — `:33`) | `meta` = `{ title, description, tags, categoryId, defaultLanguage, containsSyntheticMedia: true }`. Сам ставит `selfDeclaredMadeForKids: false` (`:116`), `defaultAudioLanguage` (`:129`), с `publishAt` всегда `private` (`:115`) |
| `listChannel({ auth, log }, maxVideos, { search })` | `src/pipeline/youtube-fill.ts:365` | возвращает `{ videos: ChannelVideo[] }` с `privacyStatus`, `publishAt`, `publishedAt`, `durationSec`, `fileName` |
| `applyUpdate({ auth, log }, plan)` | `src/pipeline/youtube-fill.ts:413`, тело — `updateBody` `:249` | только в `fill`; `plan` собирается руками по типу `PlannedUpdate` |
| `formatLocal`, `isoNoMs`, `upcomingSlots` | `src/pipeline/channel.ts:342, 339, 300` | время по Москве и свободные слоты (расписание читается из `video-studio/channel.json`) |

Тело переноса времени (`videos.update?part=status`) повторено в `run.mjs` по `panel/lib/youtube.ts:84-97` (`rescheduleBody`), а не импортировано: у `panel/package.json` нет `"type": "module"`, и tsx грузил бы панель как CommonJS рядом с ESM. `result.publishAt` у `uploadToYoutube` подставляет запрошенное время, если YouTube его не вернул (`youtube.ts:270`), поэтому подтверждение берётся отдельным `videos.list`.

## 5. Почему `run.mjs`, а не `run.ts`

Корневой `tsconfig.json:25-33` включает `**/*.ts` и `**/*.mts` и исключает только `node_modules` и `video-studio`. Файл `.ts` в `short-publish/` попал бы в проверку типов корневого Next.js-приложения и потянул за собой исходники video-studio под чужими настройками. `short-voice/tts.mjs` лежит в корне по той же причине. Запуск: `cd video-studio && npx tsx ../short-publish/run.mjs`.

## 6. Квота YouTube Data API (10 000 единиц в сутки, проект общий с инструментом канала игры — `youtube-audit.md:26`)

| Вызов | Единиц |
|---|---|
| `channels.list`, `playlistItems.list`, `videos.list` | 1 |
| `search.list` (`listChannel` с `search: true`) | 100 |
| `videos.update` (move, fill) | 50 |
| `videos.insert` (upload) | 1600 по таблице Google, которую я помню; `youtube-setup.md:179-180` пишет, что с декабря 2025 хватает на ~100 загрузок в сутки (то есть ~100). Сам не проверял |

Примерно: пробный взгляд — 5–10; загрузка одного ролика — список с поиском до и после (~210) + insert + до 8 опросов; перенос — 1 + 50 за ролик. Две загрузки и несколько переносов проходят и при 1600 за загрузку. Сброс квоты — 10:00 по Москве.

## 7. Мелочи, о которые можно споткнуться

- **Каждый пуш в `short-publish/**` выполняет текущий `job.json` заново.** MP4 и задание пушить одним коммитом; пока задания нет — держать в `job.json` пробный взгляд. `notAfter` в задании с изменениями обязателен по смыслу (в коде — нет).
- Для upload / move / fill в задании обязателен `expectChannelTitle` или `expectChannelId` — иначе стоп. id канала из `youtube-audit.md:45` — `UCBMfWLydXjrPllxIkjgdbzw`; сверить с пробным запуском, не вписывать вслепую.
- Отметка о загрузке — по sha256 файла, а не по id задания: тот же файл под новым id второй раз не уйдёт (нужно — `"force": true` у записи). Отметка «uploading» ставится до запроса; если запуск оборвался и ролика с таким названием на канале не видно — итог `needs-check`, без `force` повтора нет.
- Проверка «такое название уже есть» смотрит до 200 свежих загрузок канала (`maxVideos` в задании, до 500) и поиск по своим роликам; сравнение без учёта регистра.
- `publishAt` — не ближе 15 минут. Переносится только приватный ролик своего канала с будущим временем; уже вышедший — `not-scheduled`.
- Порядок действий — как в `actions`. После первой ошибки следующие upload / move / fill пропускаются. Поэтому в примере сначала upload с `allowSameSlot`, потом move (от дальнего слота к ближнему).
- `list` без поиска только что загруженный ролик может не показать (плейлист «Загрузки» отстаёт); после загрузки список в отчёте строится с поиском. Принудительно — `"listSearch": true`.
- Категория по умолчанию `"27"`, `containsSyntheticMedia` всегда `true`, обложка не ставится (у Shorts — кадр из ролика).
- `file` в задании — путь от папки `short-publish/`; файл может лежать в другой папке репозитория: `"../shorts/mandarin/RU/mandarin-ru.mp4"`. Пуш одних MP4 вне `short-publish/` запуск не вызывает — его вызывает пуш `job.json`.
- MP4 останутся в истории ветки `claude/short-voice`. Файл больше 100 МБ GitHub не примет.
- `short-publish/out/` в ветку с кодом не коммитить: workflow стирает её и наполняет из `claude/short-publish-out`.
- Готовый CLI тоже умеет точное время: `npm run upload -- <папка> --to youtube --publish-at <ISO>` (`src/cli/upload.ts:42`, `publish-options.ts:96-100`), папка — `video.mp4` + `youtube.json` (`upload.ts:71, 84`). Но у него нет ни проверки канала, ни защиты от второй загрузки (`upload.ts:101`, `cli/common.ts:120-121`), а «занятые слоты» он знает только по `youtube-result*.json` в соседних папках (`publish-options.ts:66`).
