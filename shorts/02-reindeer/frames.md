# Кадры — 2. ЗИМНЕЕ ЗРЕНИЕ

От GPT нужно 4 картинки (минимум 3: зимний глаз 02 можно получить перекраской 01 в монтаже). Свечение в зрачке (золотое и синее), сравнение двух отражений и схема глаза — локально: так угол гарантированно одинаковый, радужка не синеет и не появляются «лазеры».

Как пользоваться: каждый промпт ниже готов целиком — вставь его в ChatGPT и приложи файлы из строки «Приложить». В промпте уже есть единый промпт владельца (в переводе, под локацию сцены) и действие кадра. Формат — вертикаль 9:16, без надписей и логотипов. Сохраняй картинку под указанным именем. Если GPT всё же нарисовал буквы или цифры (часы, конверт, вывески) — перегенерируй.

В кадрах без героя пункты единого промпта про лицо, рот, руки и пижаму не применяются — остальные сохранены.

Порядок кадров:

1. `01-eye-summer.png` — картинка GPT
2. `02-eye-winter.png` — картинка GPT
3. Отсветы и сравнение — делается в монтаже, GPT не нужен
4. Схема глаза — делается в монтаже, GPT не нужен
5. `03-meet.png` — картинка GPT
6. `04-night-mode.png` — картинка GPT

## 01-eye-summer.png

- Что это: картинка GPT.
- Где в ролике: Сцена 1 (0–4 с). Макро глаза оленя летом. Золотой отсвет в зрачке добавляется в монтаже.
- Приложить: 01-secret.png — только как образец стиля (героя в кадре нет).
- Как применён единый промпт: Героя нет, поэтому пункты про лицо, рот, руки и пижаму не применяются. Свет — низкое летнее солнце тундры с тёплым контровым. Зрачок чистый и тёмный: отсвет рисуем сами.

Промпт (вставлять целиком):

```text
Use the attached image 01-secret.png only as the style reference: the same 3D animated-film look, materials and lighting quality. The hero does not appear in this frame — no people.

Cinematic 3D comedy (a stylized 3D animated-film still), vertical 9:16. Light: the low warm evening sun of the Arctic summer, a soft warm backlight (rim light) on the fur and the eyelashes.

Location: summer tundra, a blurred green-gold background.

Action: an extreme macro of one eye of one real Arctic reindeer; the animal looks calmly at the camera. Short brown summer coat around the eye, long eyelashes. The iris is dark brown. The pupil is large, a horizontal oval, clean and evenly dark: no glow, no coloured shine, no beam — at most one tiny white highlight near its edge (the reflected glow will be added in editing). The eye sits in the centre of the frame and takes up about half of the frame width.

One clear action in the frame. Objects are not occluded. No text, letters, digits, captions or logos anywhere in the image. Only one animal; no antlers, harness or bells in this frame.

Leave room for captions: the top 28% of the frame is calm, plain, softly blurred background only — no head, hands, objects or bright light sources rise into it; nothing important in the bottom 22%; and keep the right edge free — nothing important in the rightmost 15%.

This is the first frame of the episode. The next frame will be an edit of it with the camera locked.

Before generating, check the hands, the reflections, the light, the background and the continuity of objects. Do not use paid generation.
```

## 02-eye-winter.png

- Что это: картинка GPT.
- Где в ролике: Сцены 1–2 (≈3–9 с). Тот же глаз под тем же углом в полярные сумерки. Синий отсвет — в монтаже. Из 01 и 02 собирается сравнение.
- Приложить: 01-eye-summer.png — первый кадр выпуска (редактируем его).
- Как применён единый промпт: Меняется только сезон и свет; радужка и зрачок прежние (ограничение владельца: «радужка остаётся прежней»).

Промпт (вставлять целиком):

```text
Edit the attached image 01-eye-summer.png (the first frame of this episode). Keep the same 3D animated-film look. No people in this frame.

Cinematic 3D comedy (a stylized 3D animated-film still), vertical 9:16. Light changes: polar winter twilight — deep-blue dusk, with a faint warm glow from the horizon as the warm backlight (rim light) on the fur and the eyelashes.

Location: the same place in winter — a blurred snowy tundra background.

Lock the camera: the same eye, the same angle, framing and size; the pupil keeps its shape and position; the iris stays exactly the same dark brown. Change only the season: the coat is now thick, pale winter fur, with a few snowflakes on the eyelashes and the fur. The pupil remains clean and evenly dark: no glow, no blue shine, no beam (the reflected glow will be added in editing).

One clear action in the frame. Objects are not occluded. No text, letters, digits, captions or logos anywhere in the image. Only one animal; no antlers, harness or bells in this frame.

Leave room for captions: the top 28% of the frame is calm, plain, softly blurred background only — no head, hands, objects or bright light sources rise into it; nothing important in the bottom 22%; and keep the right edge free — nothing important in the rightmost 15%.

Before generating, check the hands, the reflections, the light, the background and the continuity of objects. Do not use paid generation.
```

## В монтаже: Отсветы и сравнение

- Что это: делается локально в монтаже, без GPT и без кредитов.
- Где в ролике: Сцены 1–2. Золотой и синий отсвет в зрачке; два отражения рядом при одинаковом угле.
- Как: Рисуется в монтаже. Мягкое свечение только внутри зрачка (маска по зрачку): золотистое на 01, синее на 02; радужка не трогается, лучей наружу нет. Сравнение — экран пополам: сверху летний глаз, снизу зимний (это один и тот же ракурс, угол одинаковый). Вместо слов — значки солнца и снежинки.

## В монтаже: Схема глаза

- Что это: делается локально в монтаже, без GPT и без кредитов.
- Где в ролике: Сцена 3 (9–16 с). Простая схема глаза в разрезе: луч проходит через сетчатку и возвращается обратно.
- Как: Рисуется в монтаже. Разрез глаза: спереди зрачок и хрусталик, сзади тонкая сетчатка, за ней полоса отражающего слоя. Тонкий светлый луч входит, проходит сетчатку (искра), отражается от слоя и идёт обратно через сетчатку (вторая искра). Летом слой золотистый; зимой он уплотняется и синеет, искр на сетчатке больше. Без слов; луч тонкий и бледный, не «лазер».

## 03-meet.png

- Что это: картинка GPT.
- Где в ролике: Сцена 4 (16–22 с), начало. Герой в зимней куртке рядом с оленем, глаза открыты.
- Приложить: 1) 01-secret.png — образец внешности героя; 2) 02-eye-winter.png — тот же олень в зимней шерсти (первый кадр выпуска летний, поэтому приложен зимний).
- Как применён единый промпт: Локация — зимняя тундра; по правилу «вне дома куртка поверх пижамы». Руки в карманах — для действия не нужны.

Промпт (вставлять целиком):

```text
Use the attached source image 01-secret.png as the appearance reference. The same young hero as in that image, in every frame: smooth clean-shaven face, freckles, brown eyes, tousled dark hair, the same proportions, no stubble. The second attached image, 02-eye-winter.png, shows the reindeer of this episode: keep the same animal — thick pale winter coat, dark brown eyes.

Cinematic 3D comedy (a stylized 3D animated-film still), vertical 9:16. Light: polar winter twilight — deep-blue dusk; a faint warm glow on the horizon gives a warm backlight (rim light) on the hero and the reindeer.

Location — outside the kitchen, keep the hero's face: open snowy tundra, calm weather. He wears a winter jacket over the dark-navy pajamas with a white stripe; the pajama collar is visible at the neck.

Action: the hero stands next to one real Arctic reindeer, a medium shot from the waist up, the hero left of centre, the reindeer right of centre; they look at each other, the hero with open, curious eyes. The reindeer wears only a simple leather collar with one small plain brass bell. No red nose, no harness, no sleigh, no other animals. The reindeer's eyes are dark and natural: no glow, no beams. Both of the hero's hands are tucked into the jacket pockets (no hands are needed for this action).

His mouth is closed — an off-screen voice does the talking. One clear action in the frame. Every hand the action needs is fully visible, wrists are connected to the sleeves, objects are not occluded. No text, letters, digits, captions or logos anywhere in the image.

Leave room for captions: the top 28% of the frame is calm, plain, softly blurred background only — no head, hands, objects or bright light sources rise into it; nothing important in the bottom 22%; and keep the right edge free — nothing important in the rightmost 15%. The antlers stay below the top 28% of the frame; the reindeer does not touch the right edge.

The next frame will be an edit of this one with the camera locked.

Before generating, check the hands, the reflections, the light, the background and the continuity of objects. Do not use paid generation.
```

## 04-night-mode.png

- Что это: картинка GPT.
- Где в ролике: Сцена 4, финал. Герой закрывает глаза, олень наклоняет голову.
- Приложить: 1) 03-meet.png — предыдущий кадр, редактируем его; 2) 01-secret.png — образец внешности героя.
- Как применён единый промпт: Финал: камера зафиксирована, меняются только действие и мимика.

Промпт (вставлять целиком):

```text
Final frame of the episode. Edit the first attached image, 03-meet.png. Use the second attached image, 01-secret.png, as the appearance reference: the same young hero — smooth clean-shaven face, freckles, brown eyes, tousled dark hair, the same proportions, no stubble.

Cinematic 3D comedy (a stylized 3D animated-film still), vertical 9:16. Light: the same polar winter twilight with the warm backlight (rim light) from the horizon.

Location: the same snowy tundra; the same winter jacket over the dark-navy pajamas with a white stripe.

Lock the camera: the same framing, background, light, jacket, collar and bell. Change only the action and the facial expressions: the hero has closed his eyes, chin slightly raised, with a calm, pleased closed-mouth smile; the reindeer tilts its head to one side and looks at him, puzzled. The reindeer's eyes stay dark and natural: no glow, no beams. The hero's hands stay in the jacket pockets.

His mouth is closed — an off-screen voice does the talking. One clear action in the frame. Every hand the action needs is fully visible, wrists are connected to the sleeves, objects are not occluded. No text, letters, digits, captions or logos anywhere in the image.

Leave room for captions: the top 28% of the frame is calm, plain, softly blurred background only — no head, hands, objects or bright light sources rise into it; nothing important in the bottom 22%; and keep the right edge free — nothing important in the rightmost 15%. The antlers stay below the top 28% of the frame.

Before generating, check the hands, the reflections, the light, the background and the continuity of objects. Do not use paid generation.
```
