# Кадры — 1. ПЕРВОЕ ЯНВАРЯ НА ОРБИТЕ

От GPT нужно 3 картинки, все три — один и тот же ракурс (камера зафиксирована): так свет можно «гасить» и «включать» наплывом в монтаже без анимации. Схема орбиты и «×16» — локально.

Как пользоваться: каждый промпт ниже готов целиком — вставь его в ChatGPT и приложи файлы из строки «Приложить». В промпте уже есть единый промпт владельца (в переводе, под локацию сцены) и действие кадра. Формат — вертикаль 9:16, без надписей и логотипов. Сохраняй картинку под указанным именем. Если GPT всё же нарисовал буквы или цифры (часы, конверт, вывески) — перегенерируй.

В кадрах без героя пункты единого промпта про лицо, рот, руки и пижаму не применяются — остальные сохранены.

Порядок кадров:

1. `01-wake.png` — картинка GPT
2. `02-dark.png` — картинка GPT
3. Схема орбиты + «×16» — делается в монтаже, GPT не нужен
4. `03-breakfast.png` — картинка GPT

## 01-wake.png

- Что это: картинка GPT.
- Где в ролике: Сцена 1 (0–4 с). Рассвет бьёт герою в глаза. Этот же кадр — «свет снова загорается» в конце сцены 2.
- Приложить: 01-secret.png — образец внешности героя.
- Как применён единый промпт: Кухня заменена модулем станции; ёлка слева стала бумажной ёлкой на липучке слева, окно справа — иллюминатором справа; «свет зимнего утра» — рассветом на орбите. Пижама та же. Руки спрятаны в спальник — в кадре не нужны.

Промпт (вставлять целиком):

```text
Use the attached source image 01-secret.png as the appearance reference. The same young hero as in that image, in every frame: smooth clean-shaven face, freckles, brown eyes, tousled dark hair, the same proportions, no stubble.

Cinematic 3D comedy (a stylized 3D animated-film still), vertical 9:16. Light: an orbital sunrise on a January morning — a hard warm golden beam from the window works as the warm backlight (rim light) on his hair and cheek; the rest of the module is dim and cool.

Location — outside the kitchen, keep the hero's face: inside a small module of an orbiting space station, zero gravity. A clean stylized interior: padded off-white wall panels, a few handrails and plain storage pouches; no labels, stickers, flags, patches or screens. He wears the same dark-navy pajamas with a white stripe; the pajama collar shows above the sleeping bag.

Action: the hero hangs upright in a grey sleeping bag strapped to the wall, zipped up to his chest, both arms inside the bag (no hands in this frame). His hair floats a little. On the wall to his left, a small flat paper Christmas tree (a plain green paper cut-out) is held by a strip of Velcro. To his right, a round window: the Sun is just coming up over the curved edge of the Earth and its beam hits him straight in the eyes — he squints, one eye half open, sleepy and annoyed.

His mouth is closed — an off-screen voice does the talking. One clear action in the frame. Every hand the action needs is fully visible, wrists are connected to the sleeves, objects are not occluded. No text, letters, digits, captions or logos anywhere in the image.

Leave room for captions: the top 28% of the frame is calm, plain, softly blurred background only — no head, hands, objects or bright light sources rise into it; nothing important in the bottom 22%; and keep the right edge free — nothing important in the rightmost 15%. The window is right of centre but fully inside the frame, away from the right edge. The face, the paper tree and the window all sit in the middle zone.

This is the first frame of the episode. The next two frames will be edits of it with the camera locked, so keep the composition simple and stable.

Before generating, check the hands, the reflections, the light, the background and the continuity of objects. Do not use paid generation.
```

## 02-dark.png

- Что это: картинка GPT.
- Где в ролике: Сцена 2 (4–9 с). Герой закрыл глаза, станция в тени Земли. Потом свет возвращается — наплыв обратно на 01-wake.png.
- Приложить: 1) 01-wake.png — первый кадр выпуска, редактируем его; 2) 01-secret.png — образец внешности героя.
- Как применён единый промпт: Свет: ночь в тени Земли, слабый тёплый контур оставлен, чтобы лицо читалось. Камера зафиксирована.

Промпт (вставлять целиком):

```text
Edit the first attached image, 01-wake.png (the first frame of this episode). Use the second attached image, 01-secret.png, as the appearance reference: the same young hero — smooth clean-shaven face, freckles, brown eyes, tousled dark hair, the same proportions, no stubble.

Cinematic 3D comedy (a stylized 3D animated-film still), vertical 9:16. Light changes: the station is now in the Earth's shadow — night. Only a dim cool blue night light inside, plus a very faint warm backlight (rim light) on his hair so that the face stays readable.

Location: the same space-station module, the same dark-navy pajamas with a white stripe (collar above the sleeping bag).

Lock the camera: the same framing, wall, sleeping bag, paper Christmas tree on its Velcro strip and window position. Change only the action, the facial expression and the light: the window now shows the dark night side of the Earth and a few stars; the hero has closed his eyes, his face is relaxed and peaceful — he is trying to sleep. Both arms stay inside the sleeping bag (no hands in this frame).

His mouth is closed — an off-screen voice does the talking. One clear action in the frame. Every hand the action needs is fully visible, wrists are connected to the sleeves, objects are not occluded. No text, letters, digits, captions or logos anywhere in the image.

Leave room for captions: the top 28% of the frame is calm, plain, softly blurred background only — no head, hands, objects or bright light sources rise into it; nothing important in the bottom 22%; and keep the right edge free — nothing important in the rightmost 15%.

Before generating, check the hands, the reflections, the light, the background and the continuity of objects. Do not use paid generation.
```

## В монтаже: Схема орбиты + «×16»

- Что это: делается локально в монтаже, без GPT и без кредитов.
- Где в ролике: Сцена 3 (9–16 с). Простая схема: станция проходит через тень Земли, Солнце неподвижно.
- Как: Рисуется в монтаже, GPT не нужен. Тёмный фон; слева неподвижное Солнце и параллельные лучи; в центре Земля; справа от неё полоса тени; вокруг — круговая орбита пунктиром, по ней идёт значок станции. В тени значок темнеет, на выходе из тени — вспышка и маленькое солнышко. Без слов и чисел расстояний (масштаб условный). «×16» рядом со значком солнца появляется только после слова «шестнадцати / sixteen».

## 03-breakfast.png

- Что это: картинка GPT.
- Где в ролике: Сцена 4 (16–23 с), финал. В иллюминаторе опять солнце, рядом парит пакетик завтрака, герой смотрит на него устало.
- Приложить: 1) 01-wake.png — освещённый первый кадр, редактируем его (а не тёмный 02-dark.png: в финале снова светло); 2) 01-secret.png — образец внешности героя.
- Как применён единый промпт: Финал по правилу «редактируй предыдущий, камера зафиксирована, меняй только действие и мимику»; за основу взят освещённый кадр.

Промпт (вставлять целиком):

```text
Final frame of the episode. Edit the first attached image, 01-wake.png (the sunlit first frame of this episode). Use the second attached image, 01-secret.png, as the appearance reference: the same young hero — smooth clean-shaven face, freckles, brown eyes, tousled dark hair, the same proportions, no stubble.

Cinematic 3D comedy (a stylized 3D animated-film still), vertical 9:16. Light: the same orbital sunrise as in the attached frame — the warm golden beam from the window as the warm backlight (rim light), the rest of the module dim and cool.

Location: the same space-station module, the same dark-navy pajamas with a white stripe (collar above the sleeping bag).

Lock the camera: the same framing, wall, sleeping bag, paper Christmas tree and window; the Sun shines through the window again. Change only the action and the facial expression: one small plain silver foil breakfast pouch with a short drinking tube (no label, no print) floats in the air between his face and the paper tree, slightly tilted; the hero is wide awake, eyes open, and looks sideways at the pouch with a tired, deadpan 'not again' face. Both arms stay inside the sleeping bag (no hands in this frame).

His mouth is closed — an off-screen voice does the talking. One clear action in the frame. Every hand the action needs is fully visible, wrists are connected to the sleeves, objects are not occluded. No text, letters, digits, captions or logos anywhere in the image.

Leave room for captions: the top 28% of the frame is calm, plain, softly blurred background only — no head, hands, objects or bright light sources rise into it; nothing important in the bottom 22%; and keep the right edge free — nothing important in the rightmost 15%. The pouch floats in the middle zone, not near the edges.

Before generating, check the hands, the reflections, the light, the background and the continuity of objects. Do not use paid generation.
```
