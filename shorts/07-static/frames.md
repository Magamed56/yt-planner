# 07-static — картинки для Gemini

Шесть картинок. К каждому запросу прикладывать `shorts/01-secret.png` (герой) — лицо, причёска,
веснушки и пропорции те же. Общий хвост каждого запроса (дописывать в конец):

> Vertical 9:16, 1080×1920. Same 3D animated-film style, lighting quality and character design as the
> reference image. Keep the boy's face, dark curly hair, freckles and proportions exactly as in the
> reference. No text, no letters, no logos, no watermark, no speech bubbles. Correct hands: five fingers.
> Keep the upper third of the frame calm and uncluttered (wall or ceiling) — captions go there.

| Файл | Зачем | Запрос (английский — так Gemini точнее) |
|---|---|---|
| `00-friend.png` | Постоянный друг героя — один раз на все выпуски | Character reference of a new recurring character, the hero's funny best friend, same age (about 17). Shorter and rounder than the hero, messy ginger hair, round glasses, a gap-toothed grin, always wearing a bright red knitted sweater. Standing, facing camera, neutral light-grey background, full body, friendly mischievous expression. |
| `01-sweater.png` | 0–2 с, вопрос | The boy in a cosy winter hallway at evening, pulling a fluffy grey wool sweater off over his head; his hair is standing straight up from static, eyes wide with surprise. A wooden door with a round metal doorknob is visible at the right edge. Medium shot, boy centred, head no higher than 35% from the top. |
| `02-knob.png` | «Трогаю ручку — бах!» | Extreme close-up: the boy's index finger about two centimetres from a round brushed-metal doorknob, just before touching. Dark blurred hallway background so a spark would stand out. No spark, no lightning, no glow in the image. Finger at left, doorknob at right, gap between them at the centre of the frame. |
| `03-charged.png` | Объяснение: заряд копится (поверх — частицы, шкала, сравнение лето/зима) | The boy standing still in the same hallway, waist-up, facing the camera, wearing the fluffy grey sweater, arms slightly away from his body, looking down at his own hands with curiosity, hair a little frizzy. Symmetrical composition, boy centred, plain calm wall behind him, empty space at both sides of him. |
| `04-highfive.png` | Реплика друга «Дай пять!» | Same hallway. The ginger friend from the friend reference (red knitted sweater, round glasses) leans in from the left with his hand raised for a high five and a huge grin. The boy at the right raises his hand hesitantly and looks at his own palm with doubt. Hands are about twenty centimetres apart. Medium shot. |
| `05-zap.png` | Развязка | Exactly the same composition, camera and background as the previous image, one moment later: their palms touch in a high five. The friend's ginger hair is standing straight up, his eyes are wide, mouth open in a comic yelp. The boy has a small guilty smile. No spark or lightning in the image. |

Искру, заряды, шкалу и сравнение «лето/зима» рисует код (`shorts/fx/`), на картинках их быть не должно.
Картинки класть в `shorts/07-static/frames/` под этими именами; `00-friend.png` потом станет общим
референсом друга.
