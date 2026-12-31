# Кадры — 3. УДАЧА ПО РАСПИСАНИЮ

От GPT нужно 4 картинки. Двенадцать ягод GPT не рисует: он рисует ОДНУ ягоду на тарелке, а сетку 3×4, исчезновение ягоды и циферблат с 12 метками собираем в монтаже из этого одного элемента.

Как пользоваться: каждый промпт ниже готов целиком — вставь его в ChatGPT и приложи файлы из строки «Приложить». В промпте уже есть единый промпт владельца (в переводе, под локацию сцены) и действие кадра. Формат — вертикаль 9:16, без надписей и логотипов. Сохраняй картинку под указанным именем. Если GPT всё же нарисовал буквы или цифры (часы, конверт, вывески) — перегенерируй.

В кадрах без героя пункты единого промпта про лицо, рот, руки и пижаму не применяются — остальные сохранены.

Порядок кадров:

1. `01-plate-grape.png` — картинка GPT
2. Сетка 3×4 и исчезающая ягода — делается в монтаже, GPT не нужен
3. `02-notice.png` — картинка GPT
4. `03-clock.png` — картинка GPT
5. Циферблат с 12 виноградинами — делается в монтаже, GPT не нужен
6. `04-guilty.png` — картинка GPT

## 01-plate-grape.png

- Что это: картинка GPT.
- Где в ролике: Сцена 1 (0–4 с) и начало сцены 4. Стол сверху, тарелка, одна ягода — исходник для сетки 3×4.
- Приложить: 01-secret.png — только как образец стиля (героя в кадре нет).
- Как применён единый промпт: Героя нет — пункты про лицо, рот, руки и пижаму не применяются. Время — вечер 31 декабря, поэтому «свет зимнего утра» заменён тёплым вечерним светом лампы и огней ёлки. Ёлка обозначена веткой с шарами.

Промпт (вставлять целиком):

```text
Use the attached image 01-secret.png only as the style reference: the same 3D animated-film look, materials and lighting quality. The hero does not appear in this frame — no people.

Cinematic 3D comedy (a stylized 3D animated-film still), vertical 9:16. Light: late evening of December 31st — warm lamp light from the right and the soft warm glow of Christmas-tree lights from the left.

Location: the kitchen table seen from directly above (a flat lay): a dark, warm wooden tabletop.

Action: a plain white rectangular ceramic plate, in portrait orientation, lies in the middle of the frame (about 45% of the frame width and about 35% of the frame height). In the exact centre of the plate lies exactly ONE pale-green grape with a tiny stem stub and a soft shadow. The rest of the plate is empty and clean: no other grapes, no crumbs, no pattern. Along the left edge of the frame, at mid-height, a small fir twig with two small glass baubles (red and gold); a few soft warm reflections of fairy lights on the wood. No hands, no cutlery. Exactly one grape — the other eleven will be duplicated from it in editing.

One clear action in the frame. Objects are not occluded. No text, letters, digits, captions or logos anywhere in the image.

Leave room for captions: the top 28% of the frame is calm, plain, softly blurred background only — no head, hands, objects or bright light sources rise into it; nothing important in the bottom 22%; and keep the right edge free — nothing important in the rightmost 15%.

This is the first frame of the episode.

Before generating, check the hands, the reflections, the light, the background and the continuity of objects. Do not use paid generation.
```

## В монтаже: Сетка 3×4 и исчезающая ягода

- Что это: делается локально в монтаже, без GPT и без кредитов.
- Где в ролике: Сцена 1 (0–4 с). 12 виноградин сеткой 3×4, одна исчезает. В сцене 4 — та же тарелка с 11 ягодами.
- Как: Собирается в монтаже из 01-plate-grape.png: ягода с тенью вырезается и ставится 12 раз (3 в ряд, 4 ряда; лёгкий поворот и разброс размера, чтобы не выглядели штамповкой). На слове «одну / one» последняя, двенадцатая (правая нижняя) исчезает с тихим хлопком — без руки и без показа еды.

## 02-notice.png

- Что это: картинка GPT.
- Где в ролике: Сцена 2 (4–9 с). Герой за столом замечает пустое место; слышен первый удар часов.
- Приложить: 1) 01-secret.png — образец внешности героя; 2) 01-plate-grape.png — первый кадр выпуска (то же дерево стола и свет).
- Как применён единый промпт: Кухня как в едином промпте, но вечер. Тарелка за нижним краем кадра; руки под столом — для действия не нужны.

Промпт (вставлять целиком):

```text
Use the attached source image 01-secret.png as the appearance reference. The same young hero as in that image, in every frame: smooth clean-shaven face, freckles, brown eyes, tousled dark hair, the same proportions, no stubble. The second attached image, 01-plate-grape.png, is the first frame of this episode: keep the same dark warm wooden tabletop and the same evening light.

Cinematic 3D comedy (a stylized 3D animated-film still), vertical 9:16. Light: late evening of December 31st — warm lamp light, and the glow of the Christmas-tree lights as the warm backlight (rim light).

Location — the kitchen: the Christmas tree with warm lights is seen through the doorway on the left, the window (dark-blue night outside) and the lit lamp are on the right. He wears dark-navy pajamas with a white stripe.

Action: a medium shot from the front, across the kitchen table (only a strip of the tabletop is visible at the bottom). The hero leans forward over the table and looks down at something lying on the table just below the bottom of the frame (the plate itself is out of frame). He has just noticed that something is missing: eyebrows up, eyes wide. Both arms are down, hands below the tabletop and out of frame (no hands are needed for this action). He is not eating; nothing in his mouth.

His mouth is closed — an off-screen voice does the talking. One clear action in the frame. Every hand the action needs is fully visible, wrists are connected to the sleeves, objects are not occluded. No text, letters, digits, captions or logos anywhere in the image.

Leave room for captions: the top 28% of the frame is calm, plain, softly blurred background only — no head, hands, objects or bright light sources rise into it; nothing important in the bottom 22%; and keep the right edge free — nothing important in the rightmost 15%.

The final frame will be an edit of this one with the camera locked.

Before generating, check the hands, the reflections, the light, the background and the continuity of objects. Do not use paid generation.
```

## 03-clock.png

- Что это: картинка GPT.
- Где в ролике: Сцена 3 (9–16 с). Часы на площади Пуэрта-дель-Соль в Мадриде. Циферблат пустой — 12 меток-виноградин и стрелки ставим в монтаже.
- Приложить: 01-plate-grape.png — первый кадр выпуска, как образец стиля (героя в кадре нет).
- Как применён единый промпт: Героя нет. Полночь: ночной свет площади вместо утреннего, тёплый контровой сохранён. Цифры на циферблате запрещены (надписи), поэтому он пустой.

Промпт (вставлять целиком):

```text
The attached image 01-plate-grape.png is the first frame of this episode: match its 3D animated-film look and warm festive mood. The hero does not appear in this frame — no people in the foreground.

Cinematic 3D comedy (a stylized 3D animated-film still), vertical 9:16. Light: midnight on New Year's Eve — a deep-blue night sky, warm festive light on the façade and a warm backlight glow behind the turret.

Location: Puerta del Sol square in Madrid, Spain — the clock turret on top of the Real Casa de Correos building: a red-brick and white-stone façade, a small square turret with a round clock, a little bell cupola and a thin mast with a small metal ball above it.

Action: a close low-angle view of the clock turret. The round clock face is the main object: it is centred horizontally, sits in the middle zone of the frame, is about half of the frame width in diameter, glows a soft plain white and is completely BLANK — no numerals, no hands, no marks (the dial will be drawn in editing). Strings of warm festive lights around; at the very bottom, soft dark out-of-focus silhouettes of a calm crowd. No flags, no banners, no signs.

One clear action in the frame. Objects are not occluded. No text, letters, digits, captions or logos anywhere in the image.

Leave room for captions: the top 28% of the frame is calm, plain, softly blurred background only — no head, hands, objects or bright light sources rise into it; nothing important in the bottom 22%; and keep the right edge free — nothing important in the rightmost 15%.

Before generating, check the hands, the reflections, the light, the background and the continuity of objects. Do not use paid generation.
```

## В монтаже: Циферблат с 12 виноградинами

- Что это: делается локально в монтаже, без GPT и без кредитов.
- Где в ролике: Сцена 3 (9–16 с). На пустой циферблат ставятся 12 меток-виноградин и стрелки.
- Как: Рисуется в монтаже поверх 03-clock.png: 12 меток — та же вырезанная ягода — на местах часовых делений, обе стрелки на двенадцати. На каждый удар часов одна метка мягко подсвечивается (показать 3–4 удара в спокойном темпе, не гонку). Цифр и слов нет.

## 04-guilty.png

- Что это: картинка GPT.
- Где в ролике: Сцена 4 (16–22 с), финал. После тарелки с 11 ягодами — виноватое лицо героя, взгляд в камеру.
- Приложить: 1) 02-notice.png — предыдущий кадр с героем, редактируем его; 2) 01-secret.png — образец внешности героя.
- Как применён единый промпт: Финал: камера зафиксирована, меняются только действие и мимика. Щёки обычные — не показываем, что он что-то глотает.

Промпт (вставлять целиком):

```text
Final frame of the episode. Edit the first attached image, 02-notice.png. Use the second attached image, 01-secret.png, as the appearance reference: the same young hero — smooth clean-shaven face, freckles, brown eyes, tousled dark hair, the same proportions, no stubble.

Cinematic 3D comedy (a stylized 3D animated-film still), vertical 9:16. Light: the same late-evening light — warm lamp light, the glow of the Christmas-tree lights as the warm backlight (rim light).

Location — the same kitchen: the Christmas tree through the doorway on the left, the window and the lit lamp on the right; the same dark-navy pajamas with a white stripe.

Lock the camera: the same framing, kitchen, table and light. Change only the action and the facial expression: the hero has straightened up a little and looks straight into the camera with a guilty, caught-out face — eyebrows raised in the middle, lips pressed together in a small awkward closed-mouth smile. He is not chewing or swallowing; his cheeks are normal. Both arms stay down, hands below the tabletop and out of frame.

His mouth is closed — an off-screen voice does the talking. One clear action in the frame. Every hand the action needs is fully visible, wrists are connected to the sleeves, objects are not occluded. No text, letters, digits, captions or logos anywhere in the image.

Leave room for captions: the top 28% of the frame is calm, plain, softly blurred background only — no head, hands, objects or bright light sources rise into it; nothing important in the bottom 22%; and keep the right edge free — nothing important in the rightmost 15%.

Before generating, check the hands, the reflections, the light, the background and the continuity of objects. Do not use paid generation.
```
