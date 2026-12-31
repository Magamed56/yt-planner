# Кадры — 4. НОВОГОДНИЙ ШАР МОРЯКОВ

От GPT нужно 5 картинок. «31 DEC» на часах, опускание красного шара и подгонка склейки по форме — локально. Экраны на площади — только размытые цветные пятна: настоящий Таймс-сквер весь в надписях и логотипах.

Как пользоваться: каждый промпт ниже готов целиком — вставь его в ChatGPT и приложи файлы из строки «Приложить». В промпте уже есть единый промпт владельца (в переводе, под локацию сцены) и действие кадра. Формат — вертикаль 9:16, без надписей и логотипов. Сохраняй картинку под указанным именем. Если GPT всё же нарисовал буквы или цифры (часы, конверт, вывески) — перегенерируй.

В кадрах без героя пункты единого промпта про лицо, рот, руки и пижаму не применяются — остальные сохранены.

Порядок кадров:

1. `01-ball-watch.png` — картинка GPT
2. `02-greenwich-ball.png` — картинка GPT
3. Шар опускается + склейка по форме — делается в монтаже, GPT не нужен
4. `03-captain.png` — картинка GPT
5. `04-crowd.png` — картинка GPT
6. `05-watch-close.png` — картинка GPT

## 01-ball-watch.png

- Что это: картинка GPT.
- Где в ролике: Сцена 1 (0–4 с). Светящийся шар на мачте, герой держит руку с электронными часами.
- Приложить: 01-secret.png — образец внешности героя.
- Как применён единый промпт: Локация — ночная площадь в духе Таймс-сквер; «свет зимнего утра» заменён ночным, тёплый контровой даёт шар. Куртка поверх пижамы. Экран часов пустой: дату ставим в монтаже. Шар стоит в заданном месте кадра — под склейку.

Промпт (вставлять целиком):

```text
Use the attached source image 01-secret.png as the appearance reference. The same young hero as in that image, in every frame: smooth clean-shaven face, freckles, brown eyes, tousled dark hair, the same proportions, no stubble.

Cinematic 3D comedy (a stylized 3D animated-film still), vertical 9:16. Light: New Year's Eve night in the city — a colourful glow from the square, and the glowing sphere above gives a warm backlight (rim light) on his hair and shoulders.

Location — outside the kitchen, keep the hero's face: a big-city square on New Year's Eve, in the spirit of Times Square in New York, seen from a low angle. He wears a winter jacket over the dark-navy pajamas with a white stripe; the pajama collar is visible at the neck and the pajama cuff peeks out of the jacket sleeve.

Action: high above, on a rooftop, a glowing sphere covered with small triangular crystal facets sits at the top of a tall pole, about to descend. The sphere is centred horizontally, its centre is about 30% of the frame height from the top, and its diameter is about one fifth of the frame width. Below, in the middle of the frame, the hero (from the waist up) looks up at the sphere and holds his left forearm raised in front of his chest, showing a digital wristwatch. The watch screen is blank: a plain pale grey-green LCD rectangle with no digits and no icons (the date will be added in editing). His left hand is fully visible, the wrist connected to the sleeve; his right hand is in the jacket pocket. The buildings around carry large screens that are only abstract, strongly blurred colour panels: no letters, no digits, no logos, and no year numerals under the sphere. The crowd behind him is soft, out-of-focus silhouettes.

His mouth is closed — an off-screen voice does the talking. One clear action in the frame. Every hand the action needs is fully visible, wrists are connected to the sleeves, objects are not occluded. No text, letters, digits, captions or logos anywhere in the image.

Leave room for captions: nothing important in the top 18% of the frame or in the bottom 20% (calm background only), and keep the right edge free — nothing important in the rightmost 15%. The watch is at chest level, above the bottom 20%.

This is the first frame of the episode. The final frame will be an edit of it with the camera locked.

Before generating, check the hands, the reflections, the light, the background and the continuity of objects. Do not use paid generation.
```

## 02-greenwich-ball.png

- Что это: картинка GPT.
- Где в ролике: Сцена 2 (4–10 с). Склейка по форме: красный шар времени в Гринвиче XIX века, шар наверху мачты.
- Приложить: 01-ball-watch.png — первый кадр выпуска (по нему ставится место и размер шара).
- Как применён единый промпт: Героя нет. Зимний день, около часа дня. Шар — на башенке обсерватории на холме над Темзой (в «порту» его не было, см. notes.md). Небо вокруг мачты чистое: шар опускаем в монтаже.

Промпт (вставлять целиком):

```text
The attached image 01-ball-watch.png is the first frame of this episode: match its 3D animated-film look. The hero does not appear in this frame — no people.

Cinematic 3D comedy (a stylized 3D animated-film still), vertical 9:16. Light: a clear winter day, about one o'clock in the afternoon — a low pale sun and a warm backlight (rim light) on the ball and the roof.

Location: Greenwich, England, in the 19th century — the roof turret of the Royal Observatory on a hill above the River Thames.

Action: on top of the turret stands a short mast with a bright red time ball raised to the top of the mast, ready to drop. The red ball must occupy exactly the same place and the same size in the frame as the glowing sphere in the attached frame: centred horizontally, its centre about 30% of the frame height from the top, its diameter about one fifth of the frame width — the two frames will be joined by a match cut on the ball. A plain pale winter sky behind the ball and the mast; nothing else crosses the mast. Far below, the river with a few tall sailing ships at anchor, sails furled. No flags, no signs.

One clear action in the frame. Objects are not occluded. No text, letters, digits, captions or logos anywhere in the image.

Leave room for captions: nothing important in the top 18% of the frame or in the bottom 20% (calm background only), and keep the right edge free — nothing important in the rightmost 15%.

The ball will be moved down the mast in editing, so keep the sky around the mast clean and even.

Before generating, check the hands, the reflections, the light, the background and the continuity of objects. Do not use paid generation.
```

## В монтаже: Шар опускается + склейка по форме

- Что это: делается локально в монтаже, без GPT и без кредитов.
- Где в ролике: Сцены 2–3. Красный шар падает по мачте; стык сцен 1→2 совмещается по шару.
- Как: Делается в монтаже на 02-greenwich-ball.png: шар вырезается, место под ним закрашивается небом и линией мачты, шар съезжает вниз примерно на два своих диаметра (быстро, с лёгким отскоком) на слове «опускался / dropped». Для склейки по форме входящий кадр чуть сдвигается и масштабируется, чтобы красный шар лёг точно на место светящегося в последнем кадре сцены 1.

## 03-captain.png

- Что это: картинка GPT.
- Где в ролике: Сцена 3 (10–16 с). Капитан на палубе сверяет хронометр; вдали шар уже внизу мачты.
- Приложить: 02-greenwich-ball.png — предыдущий кадр (то же место и день; так точнее, чем первый кадр с ночной площадью).
- Как применён единый промпт: Капитан — отдельный персонаж, не герой (пункты про внешность героя и пижаму к нему не относятся). Обе руки нужны для действия — обе видны целиком. Циферблат без цифр.

Промпт (вставлять целиком):

```text
The attached image 02-greenwich-ball.png shows the place and the day of this scene: keep the same 3D animated-film look, the same light and the same red time ball. The hero does not appear in this frame.

Cinematic 3D comedy (a stylized 3D animated-film still), vertical 9:16. Light: the same clear winter day, a low pale sun, a warm backlight (rim light).

Location: the deck of a sailing ship at anchor on the River Thames below Greenwich, 19th century.

Action: a ship's captain — a different person, not the hero: an older man with grey side-whiskers, a dark-blue wool coat with plain brass buttons and a peaked cap without a badge — stands left of centre, seen from the waist up. With both hands he holds an open wooden box with a brass marine chronometer at chest level and looks down at it, checking the time. Both hands are fully visible, the wrists connected to the coat sleeves, and the chronometer is not covered. The chronometer dial is small and plain white, with no numerals and no lettering. Far behind him, small on the hill, the observatory turret with the red ball now at the bottom of its mast.

His mouth is closed. One clear action in the frame. No text, letters, digits, captions or logos anywhere in the image. No ship name, no flags.

Leave room for captions: nothing important in the top 18% of the frame or in the bottom 20% (calm background only), and keep the right edge free — nothing important in the rightmost 15%.

Before generating, check the hands, the reflections, the light, the background and the continuity of objects. Do not use paid generation.
```

## 04-crowd.png

- Что это: картинка GPT.
- Где в ролике: Сцена 4 (16–23 с). Снова Нью-Йорк: конфетти, толпа уже празднует, герой смотрит на часы.
- Приложить: 1) 01-ball-watch.png — первый кадр выпуска, редактируем его; 2) 01-secret.png — образец внешности героя.
- Как применён единый промпт: Финальный общий план: камера зафиксирована, меняются действие и мимика; шар внизу, конфетти.

Промпт (вставлять целиком):

```text
Final wide frame of the episode. Edit the first attached image, 01-ball-watch.png (the first frame of this episode). Use the second attached image, 01-secret.png, as the appearance reference: the same young hero — smooth clean-shaven face, freckles, brown eyes, tousled dark hair, the same proportions, no stubble.

Cinematic 3D comedy (a stylized 3D animated-film still), vertical 9:16. Light: the same New Year's Eve night — the colourful glow of the square, and a warm backlight (rim light) on his hair and shoulders.

Location: the same big-city square; the same winter jacket over the dark-navy pajamas with a white stripe.

Lock the camera: the same framing, square, buildings and jacket, the same raised left forearm with the watch. Change only the action and the facial expression: it is just after midnight — confetti fills the air, the glowing sphere has come down to the bottom of its pole, the out-of-focus crowd behind him celebrates with raised arms; the hero now looks down at the watch on his wrist with a flat, deadpan face. The watch screen stays blank: a plain pale grey-green LCD, no digits, no icons. The screens on the buildings are only abstract blurred colour panels: no letters, no digits, no logos. His left hand is fully visible, the wrist connected to the sleeve; his right hand stays in the jacket pocket.

His mouth is closed — an off-screen voice does the talking. One clear action in the frame. Every hand the action needs is fully visible, wrists are connected to the sleeves, objects are not occluded. No text, letters, digits, captions or logos anywhere in the image.

Leave room for captions: nothing important in the top 18% of the frame or in the bottom 20% (calm background only), and keep the right edge free — nothing important in the rightmost 15%.

Before generating, check the hands, the reflections, the light, the background and the continuity of objects. Do not use paid generation.
```

## 05-watch-close.png

- Что это: картинка GPT.
- Где в ролике: Сцена 4, вставка на реплике Puck. Крупно часы на руке; «31 DEC» ставится в монтаже на пустой экран.
- Приложить: 04-crowd.png — предыдущий кадр (те же часы, рукав, конфетти).
- Как применён единый промпт: Лица в кадре нет. Экран часов крупный, ровный и пустой — под надпись из монтажа.

Промпт (вставлять целиком):

```text
The attached image 04-crowd.png is the previous frame: this is a close-up insert of the same moment — the same digital wristwatch, the same jacket sleeve with the dark-navy pajama cuff with a white stripe peeking out, the same confetti and lights. The hero's face is not in the frame; keep his skin tone and hand proportions.

Cinematic 3D comedy (a stylized 3D animated-film still), vertical 9:16. Light: the same New Year's Eve night, a warm backlight (rim light) on the hand and the sleeve.

Location: the same big-city square, strongly blurred behind the hand.

Action: a close-up of the hero's left wrist held still in front of the camera. The watch faces the camera straight on, without perspective distortion. Its rectangular screen is large — about one third of the frame width — sits in the middle zone of the frame and is completely BLANK: an evenly lit plain pale grey-green LCD with no digits, no icons and no reflections (the date will be added in editing). The left hand is fully visible, the wrist connected to the sleeve; no other hand in the frame. Background: strongly blurred confetti and coloured lights.

One clear action in the frame. Every hand the action needs is fully visible, wrists are connected to the sleeves, objects are not occluded. No text, letters, digits, captions or logos anywhere in the image.

Leave room for captions: nothing important in the top 18% of the frame or in the bottom 20% (calm background only), and keep the right edge free — nothing important in the rightmost 15%.

Before generating, check the hands, the reflections, the light, the background and the continuity of objects. Do not use paid generation.
```
