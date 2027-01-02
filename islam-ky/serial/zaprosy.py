#!/usr/bin/env python3
"""Запросы картинок на весь сезон: один файл на серию, плюс архив образцов, которые надо приложить.

    python3 -I islam-ky/serial/zaprosy.py <куда>      проверяет имена и что каждый образец существует или рисуется раньше
"""
import glob, sys, zipfile, io
from pathlib import Path
from PIL import Image
R = Path(__file__).resolve().parents[1]
LOOK = "from the attached reference (same face, age, freckles"
TIM = f"Tim, the ginger boy with round dark-framed glasses {LOOK} and curly ginger hair, the same dark-red cable-knit vest over a cream shirt, dark-brown trousers and brown leather shoes)"
ARDI = f"Ardi, the dark-haired boy in the white Kyrgyz ak kalpak {LOOK}, thick eyebrows and messy dark curls, the same cream linen shirt, dark-blue vest with a light ornament, sand-coloured trousers, brown boots and low rounded white ak kalpak with a dark-blue brim)"
TIMH, ARDIH = TIM.replace("and brown leather shoes", "and grey wool socks, no shoes"), ARDI.replace("brown boots", "grey wool socks, no shoes")
SIS = "Ardi's little sister, the girl of about seven in the light flowered kerchief and the long warm-yellow dress from the attached family reference (same face and freckles, white socks)"
KID = "the small neighbour boy of about four from the attached neighbours reference (same round face, short black hair, sky-blue sweater and grey trousers)"
ATA = "Ardi's grandfather from the attached grandparents reference (same kind wrinkled face, short white beard, tall white ak kalpak, dark-brown quilted vest)"
ENE = "Ardi's grandmother from the attached grandparents reference (same round warm face, large white headscarf that completely covers her hair and neck, long dark-green dress, dark-red vest)"
DOG = "the light-tan short-haired dog with floppy ears from the attached dog picture (same dog, same size)"
CAT = "the grey-and-white cat with green eyes from the attached cat picture (same cat)"
YARD = "The same grandfather's yard as in the attached garden picture and in the attached wide yard picture, if there is one: the same old apple tree, wooden fence and low wooden bench, nothing moved"
ROOM = "The same bright Kyrgyz living room as in the attached room picture: light pink-beige walls, the wooden window with light curtains on the right, patterned rugs, the low round table with a white cloth, nothing moved"
ROAD = "The same dry road with yellow grass and bare hills as in the attached road picture, hot August midday sun"
STREET = "The same sloping village street as in the attached street picture: white houses with blue shutters, the vegetable stall under the canopy at the bottom, snowy mountains far behind"
H = "Hands must be anatomically correct: each visible hand has exactly four fingers and one thumb, no extra, missing or fused fingers; thumbs point in the natural direction, wrists and elbows bend naturally, and the fingers really touch what they hold."
N = "No text, no letters, no numbers, no Arabic or Arabic-looking script, no calligraphy, no logos, no watermark, no speech bubbles, no halos, no supernatural light."
Q = "High-quality cinematic 3D animated film, the same rendering style, skin shading and character design as the attached references. Warm, sincere atmosphere, soft natural light, gentle depth of field. Vertical 9:16, 1080x1920. Faces and the main object are between 34% and 66% from the top of the frame. Keep the upper quarter calm and uncluttered and nothing important in the lowest quarter."
ONLY = {0: "No people, no hands.", 1: "Only one person.", 2: "Only these two people.", 3: "Only these three people."}


def E(change):
    return f"Edit the attached image. Keep the camera, framing, background, lighting, clothes, character design and everything else exactly the same, pixel-aligned; change only this: {change} Everything that is not mentioned stays exactly where it was. {H} {N} Vertical 9:16, 1080x1920."


def S(n, text):
    return f"{text} {ONLY[n]} {H if n else ''} {Q} {N}".replace("  ", " ")


A, T, F, P, O = "00-ardi-ky", "00-friend-ky", "00-family-ky", "00-ata-ene-ky", "00-sosedi-ky"
V1, V2, Z, D, HA = "00-veshi-1-ky", "00-veshi-2-ky", "00-zveri-ky", "00-dvor-ata-ky", "00-dom-ardi-ky"    # вещи, животные, двор дедушки, дом Арди
SER = [
("02", "sazhenec", "Саженец", [
 ("sa1-bench", "Тим хочет яблоко, а яблоня только цветёт", [T, A, "ko4-yard", D], "На дереве цветы, яблок нет. Велосипеда во дворе нет.",
  S(2, f"{YARD}, but in spring: the old apple tree is covered with white blossom and has no apples, fresh green grass, no bicycle. Morning sun. The boys sit side by side on the low wooden bench under the tree. On the left {TIM} stretches his right arm up and points at the blossoming branches, impatient and demanding, eyebrows raised, mouth closed in a pout. On the right {ARDI} looks at him with a calm amused smile, mouth closed, both hands rest on his knees.")),
 ("sa1b-now", "Тот же кадр: «Сейчас!»", ["sa1-bench"], "Поменялся рот Тима и глаза Арди.", E("Tim now speaks loudly: his mouth is wide open in the middle of a word; Ardi's eyes are gently closed as in a blink.")),
 ("sa2-corner", "Саженец брошен у забора", ["kc1-doubt", "kc5-basket", D], "Корни голые и сухие. Людей нет.",
  S(0, "The far corner of the same yard as in the attached pictures, at the foot of the same old wooden fence, camera low near the ground. The same thin apple sapling with a few green leaves lies on its side on dry cracked earth, its bare roots are uncovered and already drying, the leaves begin to droop. Harsh noon sun, a few dust specks in the air. It looks forgotten.")),
 ("sa3-apple", "Тим ест самое вкусное яблоко", [T, A, "sa1-bench"], "Одно красное яблоко, уже надкушено. Щёки у Тима полные.",
  S(2, f"The same bench under the same blossoming apple tree as in the attached bench picture, closer camera. On the left {TIM} holds one big juicy red apple with both hands, a large bite is missing, his cheeks are full, his eyes are blissfully half closed, mouth closed while chewing, a drop of juice on his chin. On the right {ARDI} watches him with a quiet knowing smile, mouth closed, both hands rest on his knees.")),
 ("sa3b-stop", "Тот же кадр: перестал жевать", ["sa3-apple"], "Глаза Тима широко открыты, яблоко чуть опущено.", E("Tim has suddenly stopped chewing: his cheeks are still full, his eyes are wide open and look at the old tree trunk, eyebrows raised, and he has lowered the apple a little; Ardi also looks at the old tree.")),
 ("sa4-save", "Тим поднимает саженец", [T, "sa2-corner"], "Саженец тот же, с сухими корнями.",
  S(1, f"The same fence corner as in the attached picture. {TIM} has fallen on both knees on the dry ground and carefully lifts the same drooping sapling with both hands, one hand under the dry roots, the other around the thin stem; he looks at the roots, worried and guilty, mouth slightly open. Late afternoon light.")),
 ("sa5-water", "Несёт воду в ладонях", [T, "kc5-basket", D], "Ладони сложены ковшиком, в них вода.",
  S(1, f"Dusk in the same yard with the same old house and wooden fence as in the attached picture. {TIM} walks very carefully toward the camera, both hands are cupped together in front of his chest and full of water, a few drops fall between the fingers; his whole attention is on the water, tongue tip between his lips, soil on his knees and on the tip of his nose. In the foreground the same sapling stands planted upright in a small round hole, slightly out of focus.")),
 ("sa6-wait", "Малыш тоже ждёт", ["kc6-pillow", O, A, V2], "У малыша маленькая пустая корзинка. На саженце молодые листья, яблок нет.",
  S(3, f"The same sunny yard, the same planted sapling with fresh green leaves, the same camera as in the attached pillow picture. Tim lies on his stomach on the grass with his head on a white pillow next to the sapling and smiles, mouth closed. On the other side of the sapling sits {KID}, he has put his tiny empty wicker basket right under the sapling and looks up at the little leaves with great hope. Behind them {ARDI} stands with a shovel on his shoulder and smiles, mouth closed. No big basket. No apples.")),
]),
("03", "konfeta", "Конфета", [
 ("mk1-laugh", "«Обманул!»", ["mo2-empty"], "Смеётся только Тим.", E("Tim now laughs proudly with an open mouth and squinted eyes, his open empty palm stays where it is; the girl's mouth is closed in a hurt pout and her eyebrows are sad.")),
 ("mk2-call", "Сестра зовёт малыша тем же кулаком", [F, O, "n09-door", V2], "Кулак девочки закрыт. Малыш бежит с корзинкой.",
  S(2, f"The same hallway of the same house as in the attached doorway picture, the wooden door is open to the sunny garden. On the left {SIS} squats on the rug and stretches out her right hand closed in a fist, with exactly the sly smile of someone who has learned a trick, mouth closed. From the open door {KID} runs in toward her, happy and trusting, a wide open-mouth smile, his tiny empty wicker basket swings in his left hand; he is in socks.")),
 ("mk3-cry", "Малыш плачет", ["mk2-call", F, O], "Ладонь девочки открыта и пустая.",
  S(2, "The same hallway and the same two children as in the attached picture, closer camera. The girl's right hand is now open, palm up, and completely empty. The small boy stands in front of her, looks at the empty palm and cries softly: lower lip pushed out, big tears on his round cheeks, the basket hangs down. The girl is no longer smiling: her eyes are wide, she is frightened by his tears, mouth slightly open.")),
 ("mk4-who", "«Кто тебя этому научил?»", [T, F, "mo2-empty"], "Тим строгий, девочка смотрит снизу вверх.",
  S(2, f"{ROOM}. On the left {TIMH} stands with both fists on his hips and looks down very strictly, eyebrows pulled together, mouth closed. On the right {SIS} stands in front of him, small, looks up at him with honest surprised eyes, mouth closed, both arms down.")),
 ("mk4b-you", "Тот же кадр: «Ты»", ["mk4-who"], "Девочка показывает пальцем на Тима. У Тима круглые глаза.", E("the girl now points at Tim with the index finger of her right hand and says one short word, her mouth is slightly open; Tim's strict look is gone: his eyes are wide and round, his eyebrows are raised, his mouth is closed.")),
 ("mk5-pockets", "Всё, что было в карманах", [T, "mo5-last", V1], "На ладони три вещи: пуговица, фантик, конфета.",
  S(1, "Close-up of Tim's two open hands held together, palms up, cream shirt cuffs and the bottom of the dark-red cable-knit vest are visible, both trouser pockets are turned inside out. On the palms lie exactly three things: one round dark-brown button with four holes, one crumpled empty candy wrapper and one last orange candy, exactly the same button, wrapper and candy as on the attached prop sheet. Warm room light, blurred background of the same living room.")),
 ("mk6-share", "Сестра делится с малышом", [F, O, "mk2-call", "mo6-half"], "У малыша половинка конфеты. На щеках ещё слёзы.",
  S(2, "The same hallway as in the attached doorway picture, warm light. The girl squats in front of the small boy and puts one half of the orange candy into his open palm. He looks at the candy with wet lashes and a beginning happy smile; she smiles warmly, mouth closed, her other hand is closed.")),
]),
("04", "bankrot", "Банкрот", [
 ("bn1-list", "Тим рисует список долгов", [T, "bk1-purse"], "В тетради рисунки, букв нет.",
  S(1, f"{ROOM}. {TIMH} sits on the rug at the low round table and draws very seriously in an open school notebook with a blue pen, tongue tip between his lips, mouth closed. On the open page, clearly visible, there are only three simple childish drawings one under another: a ball, a headscarf and a pen. No letters. The same clay money ball stands on the table next to him.")),
 ("bn2-ball", "Тим вернул мяч малышу", [T, O, "bk5-gate", V2], "Малыш обнимает мяч.",
  S(2, f"The same village street with white walls and blue wooden gates as in the attached gate picture, morning. {KID} stands in the open gate and hugs the old red-and-white ball from the attached prop sheet with both arms, his cheek pressed to it, happy, mouth closed. In front of him {TIM} squats at his height, both hands still open after giving the ball back, a guilty warm smile, mouth closed.")),
 ("bn3-sorry", "Извинился перед соседкой", [T, "bk5-gate"], "Соседка видна со спины. Ладонь Тима на груди.",
  S(2, f"Another gate on the same village street as in the attached gate picture, with flower pots on the wall. {TIM} stands facing the camera, head bowed, his right palm on his chest, he looks up guiltily from under his eyebrows, mouth slightly open as he apologises. In the foreground on the right, seen from behind, an elderly neighbour woman in a large light-blue headscarf and a long brown dress; she has gently put one hand on his shoulder. Her face is not visible.")),
 ("bn4-ardi", "Теперь краснеет Арди", [A, T, "bk6-mine"], "На бумажке рисунок: очки и монета, букв нет.",
  S(2, f"{ROOM}. Both boys sit on the rug. On the right {ARDIH} is embarrassed: red cheeks and ears, he looks away to the side with a guilty small smile, mouth closed, and holds out a small unfolded piece of paper; on the paper there are only two simple childish drawings: round glasses and one coin. On the left {TIMH} leans forward and looks at the paper in surprise, eyebrows raised, mouth closed.")),
 ("bn4b-talk", "Тот же кадр: Арди говорит", ["bn4-ardi"], "Поменялся рот Арди.", E("Ardi now speaks: his mouth is naturally half open in the middle of a word and he looks at Tim; Tim's eyes are gently closed as in a blink.")),
 ("bn5-coin", "«Теперь я богатый!»", [T, A, "bk1-purse", V1], "Монета у самой прорези копилки.",
  S(2, f"{ROOM}. Close two-shot at the low round table. In the centre stands the same round clay money ball. {ARDIH}, on the right, drops one shiny coin into its slot, the coin is right at the slot between his thumb and index finger. On the left {TIMH} hugs the money ball with both hands and beams with a wide open-mouth laugh, eyes shining.")),
 ("bn5b-smile", "Тот же кадр: рот закрыт", ["bn5-coin"], "Поменялись рот и глаза Тима.", E("Tim's mouth is closed in a huge happy smile and his eyes are gently closed as in a blink.")),
]),
("05", "silach", "Силач", [
 ("sl1-draw", "Завтра конкурс: Тим рисует коня", [T, A, "ba1-melons", "ba6-dry"], "Конь чистый, пятна нет. На плакате только рисунок звонка.",
  S(2, f"{ROOM}. {TIMH} lies on his stomach on the rug and finishes a big childish drawing of a white horse, exactly the same drawing as in the attached window picture but perfectly clean, without any stain; coloured pencils are scattered around him, he is very proud, mouth closed. Behind him {ARDIH} sits and shows a small hand-drawn poster: on it there is only one picture, a shiny round bicycle bell. No letters anywhere.")),
 ("sl2-stain", "Сок закрыл коня", ["ba2-spill", "ba6-dry"], "Красное пятно поверх коня. Людей нет.",
  S(0, "Close-up from above of the low round table with the white cloth. The same childish drawing of the white horse as in the attached window picture lies on it; a tipped-over glass lies beside it and a big wet spill of bright red berry juice covers the whole lower half of the horse and is still spreading over the paper. Coloured pencils around.")),
 ("sl3-curtain", "Сестра спряталась", ["ba2-spill", "mo2-empty"], "Видны только носки и край жёлтого платья.",
  S(1, f"{ROOM}, the camera looks at the window. The little girl has hidden behind the long light curtain: only the bulge of her small body, the hem of her warm-yellow dress and two little feet in white socks, toes turned in, are visible under the curtain. Her face and hands are not visible. Funny and a little touching.")),
 ("sl4-pencil", "Тим протягивает красный карандаш", [T, F, "ba5b-together", "sl2-stain"], "Между ними рисунок с пятном.",
  S(2, f"{ROOM}. Both sit on the rug, the same horse drawing with the large pink-red juice stain lies between them. On the left {TIMH}, calm now, holds out a red pencil to the girl with a small warm smile, mouth closed. On the right {SIS} looks at the pencil in disbelief, her eyes are still wet, her hand just begins to reach for it, mouth slightly open.")),
 ("sl5-tulips", "Пятно стало полем тюльпанов", ["sl2-stain", "ba6-dry"], "Внизу два отпечатка ладоней, большой и маленький.",
  S(0, "Close-up of the finished childish drawing hanging on a light wall between several other children's drawings, a simple red ribbon rosette is pinned to its corner. The same white horse, but the former red juice stain has become a whole field of bright red tulips around its legs. At the bottom of the sheet there are two red palm prints side by side, a bigger one and a very small one, each with four fingers and one thumb. No letters, no signatures.")),
 ("sl6-bell", "Звонок есть!", [T, F, "ba1-melons", "ko2-bell", V1], "Звонок в руке у Тима, сестра с двумя дынями.",
  S(2, f"{ROOM}. On the left {TIMH} proudly lifts a shiny round bicycle bell, the same bell as in the attached close-up, in his right hand, his thumb is on its lever, a wide open-mouth laugh. On the right {SIS} lifts two small yellow melons up at her shoulders with both hands, cheeks puffed with effort, very proud, mouth closed.")),
 ("sl6b-smile", "Тот же кадр: рот закрыт", ["sl6-bell"], "Поменялись рот и глаза Тима.", E("Tim's mouth is closed in a big happy smile and his eyes are gently closed as in a blink.")),
]),
("06", "sobaka", "Собака", [
 ("sb1-walk", "Двое идут, за ними собака", [T, A, "it1-heat", "it2-dog", Z], "Собака далеко позади, она одна.",
  S(2, f"{ROAD}. {TIM} and {ARDI} walk toward the camera side by side, tired, sweaty hair; Tim holds the same plastic bottle with one last sip of water at the bottom, mouths closed. Far behind them on the road {DOG} follows with its head low and its tongue out.")),
 ("sb2-hide", "Тим прячет бутылку", [T, "it1-heat", "it2-dog"], "Бутылка за спиной, на дне один глоток.",
  S(1, f"{ROAD}. {TIM} stands half turned and hides the plastic bottle with one last sip of water behind his back with one hand; he looks down sideways at the dog with a guilty but stubborn face, mouth closed. In front of him sits {DOG}, looks up at him, tongue out.")),
 ("sb3-lie", "Собака легла", ["it1-heat", "it2-dog", T, A], "Собака лежит. Тим оглянулся.",
  S(2, f"{ROAD}, camera very low at ground level. In the foreground {DOG} lies on its side in the dust, its eyes half closed, exhausted, alive, no wounds. Farther up the road, smaller and slightly out of focus, the two boys from the references walk away with their backs to the camera; Tim has turned his head and looks back at the dog.")),
 ("sb4-thanks", "«Даже спасибо не сказала»", [T, "it5-pour", "it2-dog"], "Тим в одном ботинке, второй в руке.",
  S(1, f"{ROAD}. {TIM}, but only one shoe on, the other foot in a grey sock, stands with the wet shoe in his right hand and the empty bottle in his left and looks after the dog with a comically offended face, mouth slightly open. In the background {DOG} trots away up the hill with its tail raised, strong again.")),
 ("sb5-rock", "Собака зовёт с камня", ["it2-dog", "it1-heat"], "Внизу у камня блестит вода. Людей нет.",
  S(0, f"Golden late light among the same dry hills as in the attached road picture. {DOG} stands on a big flat rock, looks straight at us and barks with an open mouth, tail up. At the foot of the rock, between green moss and fresh grass, a small clear spring glitters, the only green place around.")),
 ("sb6-spring", "Все пьют из родника", [T, A, "sb5-rock"], "Собака пьёт отдельно, ниже по ручью.",
  S(2, f"The same small spring at the foot of the same rock as in the attached picture. {TIM} and {ARDI} kneel at the spring, each drinks or splashes water from his own cupped hands, wet happy faces. A little lower along the stream, apart from them, {DOG} laps the water.")),
 ("sb7-home", "Домой в одном ботинке", [T, A, "sb5-rock", "it2-dog", Z], "Мокрый ботинок висит на палке. Собака идёт рядом.",
  S(2, f"Sunset on the road back to the village, white houses and poplars far ahead. {TIM}, but one foot only in a grey sock, carries a stick on his shoulder, his clean wet shoe hangs on it by the laces and drips; he grins, mouth closed. Next to him {ARDI} looks down at the dog with a smile, mouth closed. {DOG} walks right beside Tim, looking up at him.")),
 ("sb7b-talk", "Тот же кадр: Арди говорит", ["sb7-home"], "Поменялся рот Арди.", E("Ardi now speaks: his mouth is naturally half open in the middle of a word; Tim's eyes are gently closed as in a blink.")),
]),
("07", "tfu", "Тфу-тфу", [
 ("tf1-ata", "Дедушка отдаёт синий велосипед", [P, A, "ko4-yard", D], "Велосипед старый, но свежеокрашенный. У дедушки пятно краски на руке.",
  S(2, f"{YARD}, late summer, ripe red apples. On the left {ATA} rolls the same blue bicycle from the attached garden picture toward his grandson, one hand on the saddle, one on the handlebar; there is a spot of blue paint on his hand and an open can of blue paint with a brush on the grass: he has repaired and painted his own old bicycle. On the right {ARDI} has pressed both hands to his cheeks, overjoyed, mouth slightly open.")),
 ("tf2-sting", "Тим отвернулся: колет внутри", [T, "ko1-bike"], "Арди с велосипедом сзади, не в фокусе.",
  S(2, f"{YARD.replace('garden', 'bicycle')}. Close medium shot of {TIM} turned away from his friend toward the camera: the polite smile is sliding off his face, hurt envious eyes look down, mouth closed. Far behind him, softly blurred, Ardi with the blue bicycle laughs.")),
 ("tf2b-talk", "Тот же кадр: Тим бормочет", ["tf2-sting"], "Поменялся рот Тима.", E("Tim now mutters: his mouth is slightly open in the middle of a word and his eyebrows are pulled together.")),
 ("tf3-flat", "Колесо спустило", ["ko4-yard"], "Переднее колесо плоское. Людей нет.",
  S(0, "Close-up in the same yard of the front wheel of the same blue bicycle as in the attached picture: the tyre is completely flat and spread on the ground, a tiny puff of dust beside it, an apple lies in the grass. Camera very low.")),
 ("tf4-hide", "Тим спрятался за яблоней", [T, "ko4-yard"], "Виден наполовину, лицо испуганное.",
  S(1, f"{YARD}. {TIM} hides behind the thick trunk of the old apple tree and peeks out with half of his face and the fingers of one hand on the bark; he is pale and frightened, eyes wide behind the glasses, mouth closed.")),
 ("tf5-nail", "Арди нашёл гвоздь", [A, T, "tf3-flat"], "Гвоздь между двумя пальцами Арди.",
  S(2, f"The same yard and the same blue bicycle with the flat front tyre as in the attached close-up. {ARDI} squats at the wheel and holds up a small bent rusty nail between his thumb and index finger, friendly and calm, mouth closed. Beside him {TIM} squats too and stares at the nail with huge relief, mouth slightly open.")),
 ("tf5b-talk", "Тот же кадр: Арди говорит", ["tf5-nail"], "Поменялись рты.", E("Ardi now speaks: his mouth is naturally half open in the middle of a word; Tim's mouth is closed.")),
 ("tf6-patch", "Тим сам чинит колесо", [T, "tf3-flat"], "Насос в руках Тима, щека в саже.",
  S(1, f"The same yard. {TIM}, sleeves rolled up, a smear of dirt on his cheek, pumps up the front tyre of the same blue bicycle with an old hand pump, both hands on the pump handle, he works hard and with pleasure, mouth closed. A small round patch is visible on the tyre.")),
]),
("08", "koshka", "Кошка", [
 ("ks1-yarn", "В рюкзаке кошачий клубок", [T, "my5-stop", "my7-car", V2], "В руке синий клубок, улыбка пропала.",
  S(1, f"Inside the same old blue car as in the attached car pictures, the same back seat and windows. {TIM} sits with an open brown backpack on his knees and has just pulled out the small chewed ball of blue yarn from the attached prop sheet instead of food; he stares at it, the smile has just disappeared from his face, mouth closed. Village houses pass behind the rear window.")),
 ("ks1b-talk", "Тот же кадр: Тим говорит", ["ks1-yarn"], "Поменялся рот Тима.", E("Tim now speaks uncertainly: his mouth is slightly open in the middle of a word and his eyes look to the side.")),
 ("ks2-ardi", "«Кто её покормит?»", [A, "my7-car"], "Арди на том же сиденье.",
  S(1, f"The other half of the same back seat of the same old blue car as in the attached picture. {ARDI} sits with a backpack at his side, turned toward his friend outside the frame, serious and worried, eyebrows raised, mouth closed, both hands on his knees.")),
 ("ks2b-talk", "Тот же кадр: Арди говорит", ["ks2-ardi"], "Поменялся рот Арди.", E("Ardi now speaks: his mouth is naturally half open in the middle of a word.")),
 ("ks3-run", "Тим бежит домой", ["my2-pack", "my1-window", T], "Тим со спины. Кошка в окне.",
  S(1, f"The same white house with blue shutters as in the attached pictures, seen from the road. {TIM}, seen from behind, runs as fast as he can toward the house, one arm forward, dust under his shoes. In the window of the house sits {CAT} exactly as in the attached window picture and watches him.")),
 ("ks4-sorry", "Тим обнимает кошку", [T, "my6-feed", Z], "Обе руки на кошке, глаза закрыты.",
  S(1, f"The same dark wooden room of the same house as in the attached feeding picture, warm light from the open door. Close shot: {TIMH} sits on the floor and hugs {CAT} with both arms, cheek to cheek, his eyes are closed, relieved and sorry, mouth closed. The cat squints with pleasure.")),
 ("ks5-count", "Считает всех по пальцам", [T, A, "my7-car"], "Кошка заняла середину сиденья.",
  S(2, f"The same back seat of the same old blue car as in the attached picture. In the middle {CAT} lies stretched over almost the whole seat with crumbs of samsa around it. On the left {TIM} is squeezed against the door, very happy, and counts on the raised fingers of one hand: exactly three fingers are up, mouth slightly open. On the right {ARDI}, squeezed against the other door, laughs, mouth closed.")),
]),
("09", "shutka", "Шутка", [
 ("sh1-puddle", "Арди летит в лужу", [A, "ko4-yard", D], "Один ботинок, вторая нога в носке. Брызги.",
  S(1, f"{YARD}, early autumn, yellow leaves, a big muddy puddle after rain. {ARDI}, but with only one boot on and the other foot in a grey sock, has run out of the house in panic and lands with both feet right in the middle of the puddle: a big crown of splashes, arms spread for balance, eyes wide, mouth open.")),
 ("sh2-laugh", "Тим хохочет, велосипед на месте", [T, "sh1-puddle", "ko4-yard"], "Синий велосипед стоит рядом с Тимом.",
  S(1, f"The same autumn yard as in the attached puddle picture. {TIM} bends with laughter, one hand on his stomach, the other on the saddle of the same blue bicycle that stands safely behind him, eyes squeezed shut, mouth wide open.")),
 ("sh3-cow", "Корова за спиной бабушки", [P, T, "ta5-calf", "sh1-puddle", Z], "Корова спокойно жуёт.",
  S(2, f"The same autumn yard as in the attached puddle picture. In the centre {ENE} looks around in alarm with both hands pressed to her cheeks, mouth slightly open. Right behind her back stands a big calm reddish-brown and white cow, the same cow as on the attached animal sheet, and peacefully chews grass. On the left at the edge {TIM} covers his mouth with one hand, shaking with laughter.")),
 ("sh4-pass", "Азамат не верит", [O, "ta1-tree"], "Тим висит сзади вниз головой.",
  S(2, "The same apple orchard as in the attached tree picture. In the foreground Azamat from the attached neighbours reference (same straight black hair, grey wool jacket) walks past the camera, laughs with an open mouth and waves his hand dismissively: he is sure it is a joke. Behind him, slightly out of focus, Tim hangs upside down from the same branch exactly as in the attached tree picture and stretches both arms toward him.")),
 ("sh5-dusk", "Темнеет, Тим висит", ["ta1b-wait", V1], "Тот же кадр вечером. В руке звонок.", E("it is now deep dusk after sunset: dark-blue sky, last orange light on the horizon, cool shadows in the leaves; the boy is tired and sad, mouth closed; in his right hand he holds a small shiny round bicycle bell.")),
 ("sh5b-call", "Тот же кадр: зовёт тихо", ["sh5-dusk"], "Поменялся рот Тима.", E("the boy now calls weakly: his mouth is half open.")),
 ("sh6-ladder", "Арди с лестницей, вечер", ["ta2-ladder", "sh5-dusk", V2], "Тот же кадр, что ta2-ladder, но вечером.", E("it is now deep dusk with the same dark-blue sky and the last orange light as in the second attached picture; everything else stays as in the first attached picture; an old lit lantern hangs on the end of the ladder and warmly lights Ardi's face.")),
 ("sh6b-talk", "Тот же кадр: Арди говорит", ["sh6-ladder"], "Поменялся рот Арди.", E("Ardi now speaks: his mouth is naturally half open in the middle of a word.")),
 ("sh7-sorry", "Тим извиняется перед бабушкой", [P, T, "du1-porch"], "Ладонь бабушки на голове Тима.",
  S(2, f"The same wooden porch with the same lantern as in the attached porch picture, evening. {ENE} sits on the step and gently strokes Tim's curly head with one hand, a forgiving smile, mouth closed. In front of her {TIM} stands with a bowed head, his right palm on his chest, leaves in his hair, sorry, mouth closed.")),
]),
("10", "verblyud", "Верблюд", [
 ("vb1-buy", "Тим покупает сам", [T, "du0-shop", "bk1-purse", V1], "Среди монет та самая пуговица. Видны только руки продавца.",
  S(1, f"Inside the same little shop as in the attached shop picture, sunny spring morning. {TIM} stands at the wooden counter and pours a whole heap of coins out of the same round clay money ball; one dark-brown button lies among the coins. He is solemn and happy, mouth closed. Next to him stands the same new red bicycle with a brown saddle and a bare handlebar without a bell. Across the counter only the two open hands of the shopkeeper are visible.")),
 ("vb2-bell", "Свой звонок на свой велосипед", ["to2-roll", "ko2-bell", V1], "Красная рама. Руки Тима.",
  S(1, "Close-up of the handlebar of the same red bicycle as in the attached street picture. Tim's two hands with cream shirt cuffs fasten the shiny round bell from the attached close-up to the handlebar with a small screwdriver. The sunny village street is blurred behind.")),
 ("vb3-crash", "Велосипед в овощах", ["to2-roll", "to1-hill"], "Переднее колесо погнуто. Людей нет.",
  S(0, f"{STREET}. The same red bicycle has crashed into the vegetable stall: it lies among overturned wooden crates, tomatoes, cucumbers and potatoes roll over the road, the front wheel is clearly bent, a cloud of dust settles. Nobody is hurt.")),
 ("vb4-collect", "Тим собирает овощи", [T, "vb3-crash"], "Продавец виден до пояса, без лица.",
  S(2, f"The same stall after the crash as in the attached picture. {TIM} kneels on the road and puts tomatoes back into a wooden crate with both hands, he looks up guiltily, mouth slightly open as he apologises. Beside him stand the legs and the apron of the stall owner, his face is out of the frame, one of his hands passes Tim another crate.")),
 ("vb5-tied", "Синий велосипед Арди привязан", ["ko4-yard", "to1-hill", "to4-knot"], "Узел хорошо виден. Людей нет.",
  S(0, f"{STREET}. The same blue bicycle as in the attached garden picture stands calmly at a wooden post, tied to it with a thick rope and a good strong knot like in the attached knot picture. Evening sun.")),
 ("vb6-repair", "Вечером Тим чинит колесо", [T, P, "du1-porch", "to2-roll"], "Колесо снято, Тим правит спицы.",
  S(2, f"Evening at the same wooden porch with the same lantern as in the attached porch picture. {TIM} sits on the step, the bent front wheel of the red bicycle stands between his knees, he tightens a spoke with a small key, dirty hands, very concentrated, mouth closed. Next to him {ATA} holds the lantern closer for him and watches with approval, mouth closed. The red frame leans on the railing.")),
 ("vb7-carry", "Несут велосипед на плечах", [T, A, "to5-chains", "kc5-basket", D], "Цепи на велосипеде те же. Сбоку саженец с одним цветком.",
  S(2, f"Spring morning in the same yard with the same old house and fence as in the attached yard picture. {TIM} in front and {ARDI} behind carry the same red bicycle wrapped in the same heavy chains with the big padlock on their shoulders, both bent under the weight, comically exhausted, mouths closed. In the foreground stands the sapling, now as tall as their knees, with one white flower.")),
 ("vb8-flower", "Первый цветок", ["kc5-basket", O, V2], "Один белый цветок. Рядом маленькая пустая корзинка. Людей нет.",
  S(0, "Close-up of the same young apple sapling in the same yard as in the attached picture, a year later: a little thicker and taller, fresh leaves and exactly one open white-pink apple blossom with five petals, morning dew. Under it on the grass stands the tiny empty wicker basket of the small neighbour boy.")),
 ("vb9-key", "Ключ у собаки", ["it2-dog", "ko4-yard", V2], "Ключ в зубах, людей нет.",
  S(0, f"{YARD}, but in spring: white blossom, no apples, no bicycle. {DOG} sits on the grass, looks straight at the camera very pleased with itself and holds the big old iron key from the attached prop sheet in its teeth, head slightly tilted, tail blurred from wagging.")),
 ("vb10-ride", "Последний кадр: Тим везёт Арди", ["du7-bench", T, A, "to2-roll"], "Тим впереди за рулём, Арди сзади. Руки Арди раскинуты.",
  S(2, f"The same camera and the same sunny spring yard as in the attached bench picture, moving to the right. Now it is a real bicycle: the same red bicycle with a shiny bell and a rear rack. In front {TIM} pedals with both hands on the handlebar and laughs with a wide open mouth. Behind him on the rack {ARDI} sits with both arms spread wide like wings, palms open, laughing with an open mouth. The low wooden bench stands empty behind them.")),
 ("vb10b-smile", "Тот же кадр: рты закрыты", ["vb10-ride"], "Поменялись рты и глаза.", E("both boys have their mouths closed in big happy smiles and their eyes are gently closed as in a blink.")),
]),
]
if __name__ == "__main__":
    out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
    have = {Path(p).stem: p for p in glob.glob(str(R / "*/frames/*.webp")) + glob.glob(str(R / "*/frames/*.png"))}
    have = {k: v for k, v in have.items() if "mask" not in k}
    drawn, need, seen, total = {P, O, V1, V2, Z, D, HA, "du0-shop", "du0b-yard", "du0c-yard2", "du7-bench", "du7b-smile"}, {"du1-porch", "du4-hall", "du3-stars", "bk4-pen", "mo5-last", "ta3-orchard", "n07-morning", "n09-door", "ta5-calf", "my6-feed", "ko2-bell", "bk1-purse", "to5-chains", "it2-dog", "my2-pack", "kc5-basket", "ko4-yard", "to2-roll", T, A, F, "bk5-gate"}, set(), 0
    for n, code, name, pics in SER:
        t = f"СЕРИЯ {int(n)}. «{name.upper()}»: {len(pics)} НОВЫХ КАРТИНОК\nРисовать по порядку, размер 1080×1920, сохранить под указанным именем.\nОбразцы для «Приложить» лежат в obrazcy.zip. Если образца там нет, он нарисован раньше по списку.\n"
        for i, (f, title, att, chk, q) in enumerate(pics, 1):
            assert f not in have and f not in seen, f"имя занято: {f}"
            for a in att:
                assert a in have or a in drawn, f"{f}: нет образца {a}"
                if a in have: need.add(a)
            seen.add(f); drawn.add(f)
            t += f"\n■ {i}. {f}.png — {title}\nПриложить: {', '.join(att)}\nПроверить: {chk}\nЗапрос:\n{q}\n"
        (out / f"{n}-{code}.txt").write_text(t); total += len(pics); print(n, name, len(pics))
    (out / "00-lyudi.txt").write_text((R / "serial/kartinki-lyudi.txt").read_text())
    (out / "00-veshi.txt").write_text((R / "serial/kartinki-veshi.txt").read_text())
    (out / "01-dua.txt").write_text((R / "20-duba-istoriya/kartinki-5.txt").read_text())
    with zipfile.ZipFile(out / "obrazcy.zip", "w", zipfile.ZIP_STORED) as z:
        for a in sorted(need):
            b = io.BytesIO(); Image.open(have[a]).convert("RGB").save(b, "JPEG", quality=92); z.writestr(f"{a}.jpg", b.getvalue())
    print("всего новых", total, "· образцов", len(need), "·", (out / "obrazcy.zip").stat().st_size // 2**20, "МБ")
