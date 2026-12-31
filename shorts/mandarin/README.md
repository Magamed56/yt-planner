# Выпуск «Мандарин» (RU + EN)

Готовые ролики: `RU/mandarin-ru.mp4` («Суть за минуту»), `EN/tangerine-en.mp4` (английский канал).
Одни и те же три клипа и звуки; стоп-кадры подогнаны под речь каждого языка.

Пересобрать бесплатно (нужны ffmpeg и Python с Pillow, шрифт Inter):

    python3 build/make.py ru master/clips audio/sfx <папка результата>
    python3 build/make.py en master/clips audio/sfx <папка результата>

`master/clips/` — оплаченные клипы Higgsfield (повторно не генерировать). `audio/sfx-only-*.flac` — одни шумы без речи,
`audio/mix-*.flac` — готовые дорожки. `subs/` — субтитры (SRT — отдельной дорожкой, ASS — как вшиты в ролик).
