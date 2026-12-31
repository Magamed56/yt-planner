# Кадры — 5. ПИСЬМО С ОШИБКОЙ

От GPT нужно 4 картинки (минимум 3: конверт крупно можно нарисовать и в монтаже). Все конверты GPT рисует ПУСТЫМИ: адрес, «H0H 0H0» и «HA HA HA» набираются в монтаже шрифтом, где ноль отличается от буквы O.

Как пользоваться: каждый промпт ниже готов целиком — вставь его в ChatGPT и приложи файлы из строки «Приложить». В промпте уже есть единый промпт владельца (в переводе, под локацию сцены) и действие кадра. Формат — вертикаль 9:16, без надписей и логотипов. Сохраняй картинку под указанным именем. Если GPT всё же нарисовал буквы или цифры (часы, конверт, вывески) — перегенерируй.

В кадрах без героя пункты единого промпта про лицо, рот, руки и пижаму не применяются — остальные сохранены.

Порядок кадров:

1. `01-find.png` — картинка GPT
2. `02-envelope.png` — картинка GPT
3. Адрес, «H0H 0H0» и три нуля — делается в монтаже, GPT не нужен
4. `03-haha.png` — картинка GPT
5. `04-hide.png` — картинка GPT

## 01-find.png

- Что это: картинка GPT.
- Где в ролике: Сцена 1 (0–4 с). Герой достаёт забытый конверт из-под ёлки утром первого января.
- Приложить: 01-secret.png — образец внешности героя.
- Как применён единый промпт: Локация — комната с той самой ёлкой (в кухне она видна через дверь слева), ёлка слева, свет из окна справа. Конверт виден с обратной стороны и пустой. Нужна одна рука — она видна целиком.

Промпт (вставлять целиком):

```text
Use the attached source image 01-secret.png as the appearance reference. The same young hero as in that image, in every frame: smooth clean-shaven face, freckles, brown eyes, tousled dark hair, the same proportions, no stubble.

Cinematic 3D comedy (a stylized 3D animated-film still), vertical 9:16. Light: winter-morning light from a window on the right, a warm backlight (rim light); the tree lights glow softly.

Location — outside the kitchen, keep the hero's face: the living room next to the kitchen, by the Christmas tree (the same tree that is seen through the kitchen doorway), on the morning of January 1st. The tree is on the left side of the frame, the window light comes from the right. He wears dark-navy pajamas with a white stripe.

Action: the hero kneels by the tree and, with his right hand, pulls a forgotten envelope out from under the lowest branches. The cream paper envelope is seen from its back (the flap side) and is completely blank: no writing, no stamp, no postmark. He looks at it with curious, raised eyebrows. The right hand holding the envelope is fully visible, the wrist connected to the pajama sleeve, and the envelope is not covered by branches; the left arm rests behind his knee, its hand out of frame. Under the tree: a couple of opened plain gift boxes and some crumpled plain wrapping paper — no tags, no prints.

His mouth is closed — an off-screen voice does the talking. One clear action in the frame. Every hand the action needs is fully visible, wrists are connected to the sleeves, objects are not occluded. No text, letters, digits, captions or logos anywhere in the image.

Leave room for captions: the top 28% of the frame is calm, plain, softly blurred background only — no head, hands, objects or bright light sources rise into it; nothing important in the bottom 22%; and keep the right edge free — nothing important in the rightmost 15%.

This is the first frame of the episode.

Before generating, check the hands, the reflections, the light, the background and the continuity of objects. Do not use paid generation.
```

## 02-envelope.png

- Что это: картинка GPT.
- Где в ролике: Сцены 2–3 (4–16 с). Конверт крупно, лицевой стороной вверх, пустой — на нём в монтаже набирается адрес и индекс.
- Приложить: 01-find.png — первый кадр выпуска (тот же конверт, пол, ёлка и свет).
- Как применён единый промпт: Героя и рук нет. Конверт лежит ровно, края параллельны кадру — чтобы набранный текст лёг без перспективы.

Промпт (вставлять целиком):

```text
The attached image 01-find.png is the first frame of this episode: the same cream envelope, floor, tree and morning light; match its 3D animated-film look. The hero does not appear in this frame — no people, no hands.

Cinematic 3D comedy (a stylized 3D animated-film still), vertical 9:16. Light: winter-morning light from the right, a warm backlight (rim light), soft shadows.

Location: the wooden floor under the Christmas tree in the same living room, seen from directly above.

Action: the same cream envelope lies front side up on the floor. It is perfectly flat, in landscape orientation, its edges parallel to the edges of the frame; it takes up about 75% of the frame width and sits in the middle zone of the frame. The front of the envelope is completely BLANK and clean: no address, no lines, no stamp, no postmark, no window (the address will be typed in editing). Around it: scattered fir needles, the tip of a fir branch in the upper left, the edge of a red bauble on the left.

One clear action in the frame. Objects are not occluded. No text, letters, digits, captions or logos anywhere in the image.

Leave room for captions: the top 28% of the frame is calm, plain, softly blurred background only — no head, hands, objects or bright light sources rise into it; nothing important in the bottom 22%; and keep the right edge free — nothing important in the rightmost 15%.

Before generating, check the hands, the reflections, the light, the background and the continuity of objects. Do not use paid generation.
```

## В монтаже: Адрес, «H0H 0H0» и три нуля

- Что это: делается локально в монтаже, без GPT и без кредитов.
- Где в ролике: Сцена 2 (4–10 с): набор адреса и индекса. Сцена 3 (10–16 с): три нуля выделяются по одному со стуком штампа.
- Как: Набирается в монтаже поверх 02-envelope.png. Четыре строки: Santa Claus / North Pole / H0H 0H0 / Canada. Затем строка индекса увеличивается на всю ширину конверта: H0H 0H0 — латинские H, цифры 0, пробел после третьего знака. Нули по одному получают красное кольцо-штемпель со стуком штампа. Шрифт — JetBrains Mono ExtraBold (установлен в этой сессии, ноль с точкой внутри — проверено, см. font-check.png).

## 03-haha.png

- Что это: картинка GPT.
- Где в ролике: Сцена 4 (16–22 с), начало. Герой показывает свой, второй конверт; «HA HA HA» ставится в монтаже.
- Приложить: 1) 01-secret.png — образец внешности героя; 2) 01-find.png — первый кадр выпуска (та же ёлка и комната).
- Как применён единый промпт: Второй конверт другого цвета (голубой), чтобы не путать с первым. Пустой, развёрнут к камере. Одна рука держит — видна целиком.

Промпт (вставлять целиком):

```text
Use the attached source image 01-secret.png as the appearance reference. The same young hero as in that image, in every frame: smooth clean-shaven face, freckles, brown eyes, tousled dark hair, the same proportions, no stubble. The second attached image, 01-find.png, is the first frame of this episode: keep the same living room, Christmas tree and morning light.

Cinematic 3D comedy (a stylized 3D animated-film still), vertical 9:16. Light: winter-morning light from a window on the right, a warm backlight (rim light); the tree lights glow softly.

Location — outside the kitchen, keep the hero's face: the same living room by the Christmas tree, the tree on the left side of the frame. He wears dark-navy pajamas with a white stripe.

Action: the hero stands by the tree, seen from the waist up, and holds up his own, second envelope — a pale blue one — in his right hand at chest level, with its front side turned to the camera. The envelope is flat, faces the camera straight on, is about 45% of the frame width and is completely BLANK: no writing, no stamp (the writing will be added in editing). He holds it by the lower corner, so the hand does not cover the middle of the envelope; the right hand is fully visible, the wrist connected to the pajama sleeve. His left arm is already behind his back. He looks into the camera with an awkward, frozen closed-mouth smile and raised eyebrows.

His mouth is closed — an off-screen voice does the talking. One clear action in the frame. Every hand the action needs is fully visible, wrists are connected to the sleeves, objects are not occluded. No text, letters, digits, captions or logos anywhere in the image.

Leave room for captions: the top 28% of the frame is calm, plain, softly blurred background only — no head, hands, objects or bright light sources rise into it; nothing important in the bottom 22%; and keep the right edge free — nothing important in the rightmost 15%. The envelope sits in the middle zone, away from the right edge.

The final frame will be an edit of this one with the camera locked.

Before generating, check the hands, the reflections, the light, the background and the continuity of objects. Do not use paid generation.
```

## 04-hide.png

- Что это: картинка GPT.
- Где в ролике: Сцена 4, финал. Герой прячет конверт за спину и отводит глаза.
- Приложить: 1) 03-haha.png — предыдущий кадр, редактируем его; 2) 01-secret.png — образец внешности героя.
- Как применён единый промпт: Финал: камера зафиксирована, меняются только действие и мимика. Руки за спиной — по смыслу действия их не видно.

Промпт (вставлять целиком):

```text
Final frame of the episode. Edit the first attached image, 03-haha.png. Use the second attached image, 01-secret.png, as the appearance reference: the same young hero — smooth clean-shaven face, freckles, brown eyes, tousled dark hair, the same proportions, no stubble.

Cinematic 3D comedy (a stylized 3D animated-film still), vertical 9:16. Light: the same winter-morning light from the right with a warm backlight (rim light).

Location: the same living room by the Christmas tree; the same dark-navy pajamas with a white stripe.

Lock the camera: the same framing, tree, room and light. Change only the action and the facial expression: the hero has hidden the envelope behind his back — both arms are bent behind his back, and the envelope and both hands are completely hidden behind his body (nothing is in front of him); his shoulders are slightly raised, his eyes look away to the upper left, with an innocent closed-mouth smile.

His mouth is closed — an off-screen voice does the talking. One clear action in the frame. No hands are needed in view: the action itself hides them behind his back; the arms are connected to the shoulders naturally. No text, letters, digits, captions or logos anywhere in the image.

Leave room for captions: the top 28% of the frame is calm, plain, softly blurred background only — no head, hands, objects or bright light sources rise into it; nothing important in the bottom 22%; and keep the right edge free — nothing important in the rightmost 15%.

Before generating, check the hands, the reflections, the light, the background and the continuity of objects. Do not use paid generation.
```
