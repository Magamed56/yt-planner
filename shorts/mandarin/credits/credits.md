# Мандарин — из чего собран ролик

- Картинки: четыре кадра от владельца (ChatGPT), 1080×1920.
- Оживление: Higgsfield, модель Seedance 2.0 Mini, 720p, три клипа 4 + 4 + 5 с = 13 кредитов, по одному дублю (31.12.2026). Лежат в `master/clips/`. Для английской версии видео не оплачивалось повторно.
- Голоса: Gemini TTS `gemini-3.8-flash-tts`, бесплатная квота. Рассказчик — Achird, второй персонаж — Puck. Записи — `audio/voice/`.
- Звуки (все CC0 1.0, из npm-пакетов): шаги `footstep_carpet_*`, `footstep_wood_*` (Kenney) и `squish-5` — пакет `game-sound-effects@0.2.6`; взмахи `swish-soft`, `swish-medium` — `@fastmotion/sfx@0.7.0` (SFX Kit by Wyzowl). Лежат в `audio/sfx/`.
- Музыки нет.
- Шрифт надписей: Inter ExtraBold (SIL OFL).
- Сборка: `build/make.py` (ffmpeg), настройки языка — `build/ru.json`, `build/en.json`. Голос не ускорялся: из дубля вырезана только тишина внутри пауз.
