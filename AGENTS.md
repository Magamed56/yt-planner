<!-- BEGIN:nextjs-agent-rules -->

# This is NOT the Next.js you know

This version has breaking changes — APIs, conventions, and file structure may all differ from your training data. Read the relevant guide in `node_modules/next/dist/docs/` (resolved from this file's directory; in monorepos the `next` package may not be visible from the repo root) before writing any code. Heed deprecation notices.

This block is written and re-added by `next dev` — verify at `node_modules/next/dist/server/lib/generate-agent-files.js`. Removing it from a diff only re-creates the uncommitted change; committing it with your work keeps the tree clean.

<!-- END:nextjs-agent-rules -->

# Shorts («Суть за минуту» / What If Daily)

Ролики-Shorts делаются в папке `shorts/`. Перед любой работой с ними прочитай `shorts/RULES.md` —
постоянные правила владельца (без Higgsfield и платных генераций, вопрос голосом в начале, субтитры,
персонажи, порядок работы, проверка). Инструменты: `shorts/build/` (монтаж), `shorts/fx/` (эффекты),
`short-voice/` (озвучка Gemini через GitHub). Ничего не публиковать без команды владельца.

Герои на всех каналах одни: **Ардимек (Арди) / Ardimek (Ardi)** и его лучший друг **Тимрик (Тим) / Timrik (Tim)**.

# Кыргызский исламский канал

Отдельное направление в папке `islam-ky/`. Перед любой работой с ним прочитай `islam-ky/RULES.md` (религиозные правила,
голоса, картинка, порядок работы) и `islam-ky/profile.json`; сценарий каждого выпуска проверяй
`python3 -I islam-ky/build/episode.py islam-ky/<выпуск>`. На русский и английский каналы эти правила не распространяются.
Ничего не публиковать без подтверждения владельца.
