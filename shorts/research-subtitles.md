# Субтитры в вертикальных Shorts: размер и место (01.01.2027)

Поиск в интернете, страницы целиком не открывались — цифры из выдачи. Где источник продаёт
свой редактор субтитров, это помечено: таким цифрам веры мало.

## Что нашлось

1. **Официальной таблицы YouTube в пикселях нет.** Сторонние шаблоны для кадра 1080×1920:
   осторожный вариант — сверху занято 288 px, снизу 672 px, справа 192 px, слева 48 px
   (свободно 840×960); мягкий вариант — сверху ~225 px, снизу ~575 px.
   Вывод один у всех: проверять на телефоне.
2. **Размер букв.** Блоги редакторов (продают свой продукт): 60–85 px жирным шрифтом на 1080×1920,
   для «караоке» по 2–3 слова — ближе к 85. Один из них же пишет «7–10 % высоты кадра» — это
   противоречит его собственным пикселям, цифре не верим. BBC для обычного ТВ-кадра: высота строки
   около 8 % высоты видео, не больше двух строк.
3. **Статистика удержания.** Честных замеров «крупные против мелких» или «сверху против снизу»
   для Shorts не нашлось. Есть старые замеры про субтитры вообще: Facebook — +12 % времени
   просмотра, Discovery Digital Networks / 3Play — +7,3 % просмотров. Цифры «+20–40 % от
   динамических субтитров» — только из блогов продавцов, без описания метода.
4. **Глаза.** Исследования движения глаз: субтитр сильно притягивает взгляд, зритель прыгает между
   лицом и текстом; людям удобнее, когда подпись стоит на одном и том же месте и близко к тому,
   куда они смотрят. Прямого сравнения «верх / центр / низ» на телефоне не нашлось
   (есть работа 2026 года про одну и две строки в вертикальном видео, но не про место).

## Что было у нас и что стало

| | было | стало |
|---|---|---|
| кегль подписи | 88 px (буква ~65 px, 3,4 % высоты кадра) | 110 px (буква ~81 px, 4,2 %) |
| верх подписи | 166 px — в зоне верхних значков | 250 px (текст с ~270 px) |
| длинная подпись | ужималась до 73–84 px | переносится на вторую строку, кегль тот же |
| заголовок-вопрос | 98 px, верх 112 px | 116 px, верх 215 px |

На телефоне (экран ~14 см в высоту, 30 см от глаз) буква была ~4,7 мм, стала ~5,9 мм.
Читается и то и другое; крупнее — быстрее схватывается за 0,6–1 с, пока подпись на экране.

Подписи оставлены сверху, а не внизу/по центру: там у нас лицо, руки и предмет, а нижнюю
треть кадра закрывают название, описание и кнопки YouTube.

## Как применять

    python3 -I shorts/build/restyle.py shorts/<выпуск>/build/<язык>.json            # 110 / 250 / 116 / 215
    python3 -I shorts/build/restyle.py <настройки> --size 120 --top 260             # свои числа

`restyle.py` масштабирует и ручные правки отдельных подписей. Перенос на две строки делает
сам сборщик (`wrap` в `story.py` и в `mandarin/build/make.py`).

## Источники

- https://www.socialync.io/tools/safe-zones/youtube-shorts
- https://adkit.so/tools/safe-zones/youtube
- https://www.revid.ai/youtube-shorts-safe-zone
- https://postlinkapp.com/blog/youtube-shorts-size-and-dimensions
- https://reap.video/blog/short-form-video-safe-zones
- https://zeely.ai/blog/youtube-safe-zones/
- https://blitzcutai.com/blog/best-caption-size-youtube-shorts-2026 (продавец)
- https://www.opus.pro/blog/youtube-shorts-caption-subtitle-best-practices (продавец)
- https://www.rev.com/blog/best-open-caption-font-sizes-for-videos-on-social-media (продавец)
- https://bbc.github.io/csun/how_big_should_subtitles_be/index.html
- https://clevercast.com/bbc-subtitling-guidelines
- https://backlothelp.netflix.com/hc/en-us/articles/215346638-Russian-Timed-Text-Style-Guide
- https://www.3playmedia.com/blog/studies-find-captions-improve-engagement
- https://www.kapwing.com/resources/subtitle-statistics/
- https://onlinelibrary.wiley.com/doi/10.1002/acp.70262
- https://www.researchgate.net/publication/304189865_Region-of-Interest-Based_Subtitle_Placement_Using_Eye-Tracking_Data_of_Multiple_Viewers
- http://refractory.unimelb.edu.au/2015/02/07/kruger-szarkowska-krejtz/
