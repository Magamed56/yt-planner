# Обложки и субтитры для Shorts: что говорят данные

Дата сбора: 31.12.2026. Каналы: «Суть за минуту» (RU) и What If Daily (EN), ролики 20–24 с, 9:16.

**Как собрано и чему верить.** Только веб-поиск. Сами страницы из этой сессии открыть не удалось: сеть закрыта для support.google.com, blog.youtube и metricool.com (их нужно разрешить в сетевых настройках сессии, если нужна сверка). Поэтому все цитаты и цифры — из пересказа поисковой выдачи и вторичных публикаций, первоисточник я глазами не читал. Два пункта стоит проверить на своём канале за пару минут: есть ли кнопка загрузки обложки и применяется ли обложка, поставленная через API.

Метки: **[официальные данные]** — слова YouTube/Google; **[исследование, N=…]** — замер с названным размером выборки; **[мнение/практика]** — совет без данных.

## Коротко

1. В ленте Shorts обложки нет вообще: ролик запускается сам. Обложку видят в поиске, на вкладке Shorts канала, на полке Shorts на главной, в подписках, на страницах хэштега и звука.
2. Из ленты приходит большая часть просмотров: 61,54% всех просмотров в выборке Metricool (799 718 видео, 2026). Значит главная «обложка» — первый кадр и первая секунда ролика.
3. Свою картинку-обложку для Shorts теперь загрузить можно: с 24.07.2026 партнёрам, с 23.11.2026 всем авторам (компьютер и телефон, нужен подтверждённый аккаунт), через API — с 03.11.2026. Менять после публикации можно. A/B-теста обложек для Shorts нет.
4. Данных, какой стиль обложки лучше именно для Shorts, не существует. Большие замеры сделаны на длинных видео, и там лицо, контраст и насыщенность не отличают удачные ролики от провальных.
5. Что в данных всё же видно: текста мало (у 52% хитов до 3 слов, у 28% текста нет) и он не повторяет название (дублируют только 6,3% хитов).
6. ИИ-обложки разрешены. Метка «изменённый или синтетический контент» нужна для реалистичного видео, а не для мультфильма и не для обложки. Нельзя одного: обещать на обложке то, чего нет в ролике.
7. Про субтитры «верх или низ» честных данных нет. Есть цифры продавцов инструментов, они противоречат друг другу и идут без методики.
8. Твёрдо известны только зоны интерфейса. По шаблону Google для кадра 1080×1920 свободен прямоугольник 840×960: сверху занято 288 px, снизу 672 px, слева 48 px, справа 192 px. Для обычной (не рекламной) ленты YouTube цифр не публикует.
9. «85% смотрят без звука» — это про Facebook 2016 года. По данным Google (2016) более 95% видео на YouTube смотрят со звуком; свежей цифры для Shorts нет.
10. Наш вывод: субтитры наверху — нормально, если это полоса 300–560 px от верха, а не самый край. Героя и предмет держим в середине, низ кадра пустой. Обложка — тот же сильный кадр плюс 2–3 крупных слова в той же верхней полосе.

## A. Насколько обложка вообще важна для Shorts

**Где обложка показывается**

- [официальные данные] Справка YouTube (формулировка 2024 года): кадр-обложка Shorts «appears in search results, hashtag and audio pivot pages, and your channel page». https://support.google.com/youtube/answer/72431
- [мнение/практика] vidIQ, 2026: в ленте Shorts обложки нет; видна в поиске, на страницах каналов, в подписках и на главной. Там поверх неё лежит интерфейс YouTube, поэтому текст и лицо нельзя ставить к краям. https://vidiq.com/blog/post/youtube-shorts-custom-thumbnails/
- [официальные данные] YouTube, сентябрь 2024: обложки Shorts «не так важны», как у обычных видео, потому что большинство зрителей встречает Shorts в ленте. https://www.searchenginejournal.com/youtube-rolls-out-new-shorts-thumbnail-editing-features/526162/
- [официальные данные] Todd Sherman, руководитель продукта Shorts, август 2023: большая часть трафика Shorts идёт из ленты, а не с полки, поэтому отдельные обложки тогда делать не стали. https://www.searchenginejournal.com/youtube-explains-how-shorts-algorithm-works/494953/

**Какая доля просмотров идёт из ленты**

- [исследование, N=799 718 видео с 71 177 аккаунтов] Metricool, 2026 (сравнение февраля 2025 и февраля 2026): лента Shorts — 61,54% всех измеренных просмотров (19 895 798 605), поиск YouTube — 8,80% (2 845 787 066), подписчики — около 11%. https://metricool.com/youtube-shorts-algorithm/ · https://metricool.com/press-release-youtube-study-2026/ · https://www.tubefilter.com/2026/08/03/youtube-shorts-long-form-study-metricool/
  Оговорка: в знаменателе все видео выборки, и длинные, и Shorts. Для самих Shorts доля ленты выше, но отдельной цифры в найденном нет.
- [мнение/практика, опубликовано в официальном блоге YouTube 28.01.2025] Автор Jenny Hoyos: «Thumbnails are not important because 99.9% of the views are coming from the Shorts feed… As far as channel marketing and branding, I think thumbnails are very important». Это её слова о своём канале, а не замер YouTube. В пересказах цитату иногда приписывают Шерману — это ошибка. https://blog.youtube/creator-and-artist-stories/youtube-shorts-deep-dive/
- [официальные данные] Для ленты у YouTube свои метрики: «Shown in feed» и «How many chose to view» (остались смотреть или смахнули). Нормы «хорошего» значения YouTube не публикует. https://ripclip.org/youtube-shorts-analytics-explained

**Что из этого следует**

- У нового канала без подписчиков почти все просмотры будут из ленты. Там решают первый кадр и первая секунда, обложка на них не влияет.
- Обложка работает в трёх местах: поиск (наши темы «почему…» как раз ищут), вкладка Shorts на канале (зритель зашёл и решает, смотреть ли ещё и подписываться) и полка Shorts на главной и в подписках.
- Поэтому делать обложку стоит, но тратить на неё больше 5 минут на серию — нет.

## B. Что технически можно сегодня

| Дата | Что изменилось | Метка и источник |
|---|---|---|
| авг. 2023 | Обложка Shorts — только кадр из ролика, выбирается в приложении при загрузке | [официальные данные] https://www.searchenginejournal.com/youtube-explains-how-shorts-algorithm-works/494953/ |
| сент. 2024 | В приложении (iOS, Android) на выбранный кадр можно наложить текст, эмодзи, фильтр; кадр можно сменить после публикации. Свою картинку загрузить нельзя | [официальные данные] https://www.searchenginejournal.com/youtube-rolls-out-new-shorts-thumbnail-editing-features/526162/ |
| 24.07.2026 | Блог YouTube: партнёры (YPP) могут загружать свою обложку Shorts; на компьютере появились три предложенных кадра; генерация обложек в Ask Studio — только для длинных видео | [официальные данные] https://blog.youtube/news-and-events/youtube-studio-custom-thumbnail-updates/ · https://www.tubefilter.com/2026/07/24/youtube-shorts-custom-thumbnails-neal-mohan-feature-update/ |
| 14.09.2026 | API: предел размера файла обложки вырос с 2 МБ до 50 МБ | [официальные данные] https://developers.google.com/youtube/data/revision_history |
| 03.11.2026 | API: `thumbnails.set` принимает обложки Shorts после окончания обработки видео; в ресурсе появилось поле `shortsAspectRatio` | [официальные данные] https://developers.google.com/youtube/data/revision_history · https://developers.google.com/youtube/data/reference/rest/v3/thumbnails/set |
| 23.11.2026 | Neal Mohan: своя обложка Shorts доступна всем авторам, с компьютера и телефона | [официальные данные в пересказе СМИ] https://www.tubefilter.com/2026/11/25/youtube-shorts-thumbnails-all-creators/ · https://www.netinfluencer.com/youtube-opens-custom-shorts-thumbnails-to-all-creators/ · https://techbriefly.com/2026/11/25/youtube-enables-custom-shorts-thumbnails-for-all-creators/ |

**Подробности и расхождения**

- Требование: подтверждённый аккаунт (телефон). Подписчики и участие в партнёрке после 23.11.2026 не нужны. [официальные данные в пересказе] https://www.netinfluencer.com/youtube-opens-custom-shorts-thumbnails-to-all-creators/
- Замена после публикации: можно и загрузить другую картинку, и выбрать другой кадр. [официальные данные в пересказе] https://techbriefly.com/2026/11/25/youtube-enables-custom-shorts-thumbnails-for-all-creators/ · https://quasa.io/ru/stories/youtube-otkryl-oblozhki-shorts-vsem-avtoram-i-razreshil-menyat-ih-pozzhe
- Справка YouTube, судя по пересказам, существует в двух версиях: в одной своя обложка Shorts «только в Studio на компьютере», в другой есть шаги для приложения Studio на Android. Похоже, справка отстаёт от запуска. Проверить просто: Studio → Контент → ролик → Изменить → обложка, есть ли «Загрузить файл». https://support.google.com/youtube/answer/72431
- API. Официальная документация: вызывать `thumbnails.set` для Shorts только когда `processingDetails.processingStatus` стал `succeeded`, иначе обложка «might not be applied». Разработчики это подтверждают: обложка, поставленная через 5 секунд после загрузки, пропала (https://github.com/DayMoonDevelopment/post-for-me/issues/420). Есть и жалобы, что вызов возвращает успех, а обложка не меняется (https://github.com/gitroomhq/postiz-app/pull/2295, со ссылкой на комментарий июля 2026 — то есть до изменения 03.11.2026) и что картинка не доходит до полки Shorts на канале (https://github.com/Oghenefega/ClipFlow/issues/460). [мнение/практика] Вывод: ставить после обработки и один раз проверить глазами на телефоне.
- Размер. Формат 9:16. В пересказах справки называют рекомендуемые 2160×3840 и минимум 640 px по высоте; 1080×1920 называют практичным размером. Официальную страницу со спецификацией я открыть не смог. [мнение/практика] https://youmind.com/blog/how-to-change-youtube-shorts-thumbnail-and-size-guide · https://www.builtbyfoundry.io/blog/youtube-shorts-custom-thumbnails-2026-5-checks
- Обрезка. Карточка на вкладке Shorts ближе к 2:3: у картинки 1080×1920 срезается около 150 px (7,8%) сверху и снизу — это сторонний замер, не данные YouTube. Горизонтальную обложку 16:9 на вертикальном ролике YouTube заменяет автоматической 4:5 на главной, в «Навигаторе» и подписках. [мнение/практика] https://byso.online/blog/youtube-shorts-thumbnail-size · https://www.netinfluencer.com/youtube-opens-custom-shorts-thumbnails-to-all-creators/
- A/B-теста нет. Справка YouTube «A/B test titles & thumbnails»: для Shorts недоступно. [официальные данные] https://support.google.com/youtube/answer/16391400

## C. Какие обложки работают: что данные, а что советы

**Главное: по обложкам именно Shorts измерений нет.** YouTube не даёт их тестировать, а все крупные замеры сделаны на длинных видео. Ниже — они, с этой оговоркой.

| Замер | Выборка | Что нашли | Слабое место |
|---|---|---|---|
| vidIQ Research, июнь 2026 https://vidiq.com/research/youtube-thumbnail-study/ | [исследование, N=500] хиты среди длинных видео, 30 ниш, каналы от 10 000 подписчиков | Лицо — у 69% (у топ-100 — 75%, у топ-50 — 80%). Текст есть у 72%; у 52% — три слова и меньше, включая 28% без текста; медиана у обложек с текстом — 5 слов. Контрастный цвет — 56%. Преувеличенная гримаса — примерно у 1 из 20 | Только победители, без контрольной группы: это «как принято», а не «что помогает» |
| 1of10, 2026 https://1of10.com/research/youtube-thumbnails | [исследование, N=10 280] длинные видео на английском, хит против обычного ролика того же канала | Лицо — у 60% и в хитах, и в обычных. Ни цвет, ни стрелки не выделяются | Продавец сервиса; корреляция |
| 1of10, 2025 https://www.searchenginejournal.com/do-faces-help-youtube-thumbnails-heres-what-the-data-says/563944/ | [исследование, N>300 000] «вирусные» видео 2025 года | С лицом и без лица — в среднем одинаково; несколько лиц лучше одного; зависит от ниши | Только успешные ролики |
| Eden, 2026 https://eden.so/blog/what-makes-a-good-youtube-thumbnail/ | [исследование, N=507 478 длинных видео, 8 691 канал; разобрано 2 960 обложек] хит против провала на том же канале, Shorts исключены | Лицо — 84,2% у хитов и 82,2% у провалов. Яркость, контраст, насыщенность — без разницы. Текст: 62% хитов пишут заглавными; только 6,3% хитов повторяют на обложке название | Продавец сервиса; корреляция |
| Netflix, 2014–2016 https://about.netflix.com/en/news/the-power-of-a-picture | [официальные данные Netflix, размер выборки не назван] | Лицо со сложной эмоцией работает лучше спокойного; больше трёх человек в кадре — хуже (второе — по пересказу TechRadar) | Старо; это афиши фильмов, не YouTube |
| Joyspace, около декабря 2025 https://joyspace.ai/thumbnails-for-shorts-ab-test-results | [исследование, «50 каналов, 1 млн+ показов», методика не раскрыта] | В ленте Shorts эффект обложки — 0%; в поиске Shorts с читаемым текстом на обложке — CTR выше на 85% | Продавец; непонятно, как тестировали, если YouTube этого не позволяет. Считать слабым |

**Что можно считать подтверждённым**

- Лицо на обложке — привычка успешных каналов, но не причина успеха: на трёх выборках разницы между хитами и не-хитами нет.
- Выкручивать контраст и насыщенность ради просмотров бессмысленно (Eden). Контраст нужен для читаемости на маленькой карточке, это другая задача.
- Текста мало, и он не дублирует заголовок.

**Что остаётся советом без данных** [мнение/практика]

- Крупный предмет, «крючок любопытства», единый вид серии — здравый смысл и брендинг (см. слова Hoyos в разделе A), замеров нет.
- Ошибки: текст у краёв (срежется или уйдёт под интерфейс), мелкий текст, обложка обещает то, чего нет в ролике (это уже нарушение правил, раздел D).

## D. Обложки, сделанные ИИ

**Правила**

- [официальные данные] Блог YouTube, 18.03.2024: раскрывать нужно реалистичный изменённый или синтетический контент. Не нужно — если контент «clearly unrealistic, animated, includes special effects, or has used generative AI for production assistance». Наш 3D-мультфильм подходит под исключение. https://blog.youtube/news-and-events/disclosing-ai-generated-content · https://support.google.com/youtube/answer/14328491
- [мнение/практика, пересказ справки] ИИ-помощь с обложкой, заголовком, сценарием — «production assistance», сама по себе метки не требует. Исключение: реалистичная обложка с настоящим человеком там, где он не был. https://talhaaslan.com/en/blog/youtube-altered-or-synthetic-content-label-when-disclosure-is-required/
- [официальные данные в пересказе] Обложка подчиняется правилам сообщества. Вводящая в заблуждение обложка — раздел «спам и обман»: сначала предупреждение, при повторе — страйк; саму обложку могут снять. За повторные нарушения — потеря права на свои обложки на 30 дней (последнее — один вторичный источник). https://www.isthisclickbait.com/blog/youtube-clickbait-policy/ · https://cut.pro/en/blog/youtube-shorts-custom-thumbnail-everyone-2026
- [официальные данные] Отдельно про серию, а не про обложку: с 15.07.2025 правило монетизации называется «inauthentic content» — не монетизируется массовый шаблонный контент «с малой вариацией», в том числе ИИ-ролики по общему шаблону без собственного взгляда автора. Для нас это довод, чтобы в каждом выпуске были свой факт и своя шутка. https://support.google.com/youtube/answer/1311392
- Данных, что ИИ-обложка работает лучше или хуже кадра из ролика, я не нашёл.

**Как сделать бесплатно**

1. Самое простое: в приложении YouTube при загрузке нажать карандаш на обложке, выбрать кадр, добавить текст. Работает с сентября 2024, ничего не нужно.
2. Лучше по качеству: взять исходную картинку эпизода (не кадр из сжатого видео), наложить 2–3 слова скриптом или в бесплатном редакторе (Canva, Photopea, Figma), сохранить 1080×1920 и загрузить через Studio или `thumbnails.set`.
3. Отдельную картинку под обложку имеет смысл генерировать, только если в ролике нет ни одного кадра, где герой и предмет крупно и вместе. Генерация Ask Studio внутри YouTube пока только для длинных видео.

## E. Субтитры: где ставить

**Верх, центр или низ — есть ли данные**

Честный ответ: надёжных данных о влиянии положения субтитров на удержание или просмотры нет. Что нашлось:

- [мнение/практика] Блоги продавцов: «субтитры в нижней трети работают на 10–15% хуже», и тут же другой советует нижние 30% как стандарт. Методики нет. https://dev.to/clamper_ai/how-ai-caption-styles-affect-watch-time-and-engagement-409i · https://dev.to/clamper_ai/why-burned-in-captions-double-your-short-video-watch-time-402j
- [исследование, «около 14 000 видео», методика не раскрыта] Tapescribe, 2026: субтитры сверху против «центр-низ» — в среднем +6% досмотров. Продавец, проверить нельзя. https://tapescribe.com/blog/video-captions-best-practices-2026
- [исследование, N не установлен] Дипломная работа Утрехтского университета, айтрекинг: на субтитры вверху кадра смотрели заметно меньше, чем на субтитры в середине. Автор делает вывод, что верхнее положение может быть разумнее; почему — в найденном пересказе не объяснено. Мерили взгляд, а не досмотры. https://studenttheses.uu.nl/handle/20.500.12932/46814
- [исследование, N=211] Li, Applied Cognitive Psychology, 2026, вертикальное видео TikTok, айтрекинг через камеру телефона: на двухстрочные субтитры уходит больше времени взгляда, к ним позже переводят глаза и в 1,23 раза чаще возвращаются, чем к однострочным. Вывод для нас: одна строка лучше двух. https://onlinelibrary.wiley.com/doi/10.1002/acp.70262
- [исследование, N=40] Kurzhals и др., CHI 2017: субтитры рядом с говорящим дают больше фиксаций на важных частях картинки и короче движения глаз, чем субтитры внизу по центру. Вывод: текст должен стоять вплотную к действию. https://dl.acm.org/doi/abs/10.1145/3025453.3025772
- [исследование] Смещение взгляда к центру экрана — устойчивый эффект в айтрекинге. https://www.researchgate.net/publication/5633533_The_central_fixation_bias_in_scene_viewing_Selecting_an_optimal_viewing_position_independently_of_motor_bases_and_image_feature_distributions

**Зоны интерфейса Shorts для кадра 1080×1920**

Официальных цифр для обычной ленты YouTube не публикует. Есть шаблон Google для рекламы в Shorts (я видел его только в пересказе нескольких сайтов, которые сходятся в цифрах) и сторонние замеры.

| Источник | Сверху | Снизу | Справа | Слева |
|---|---|---|---|---|
| Шаблон Google для рекламы в Shorts [официальные данные в пересказе] https://adchecklab.com/articles/youtube-shorts-safe-area-dimensions · https://www.somake.ai/blog/youtube-shorts-aspect-ratio · https://www.revid.ai/youtube-shorts-safe-zone | 288 px (15%) | 672 px (35%) | 192 px (18%) | 48 px (4%) |
| Пять сторонних замеров обычной ленты, 2026 [мнение/практика]; какая цифра с какого сайта, в пересказе не указано: https://kreatli.com/safe-zone-checker/youtube-safe-zone-checker · https://clear-cortex.com/insights/youtube-shorts-safe-zones · https://reformat.video/tools/youtube-shorts-safe-zone · https://filmscribe.ai/en/tools/youtube-shorts-safe-zone · https://clipugc.com/tools/youtube-shorts-safe-zone | 154–309 px | 380–576 px | 49–173 px | около 49 px (один замер) |

- По шаблону Google свободный прямоугольник — 840×960 px, от точки x=48, y=288. То есть всё важное между 288 и 1248 px по высоте.
- Что где: сверху — поиск и меню; снизу — канал, «Подписаться», название, звук; справа — лайк, дизлайк, комментарии, «Поделиться», ремикс.
- Рекламный шаблон строже обычной ленты (в рекламе снизу ещё кнопка). Сторонние замеры между собой не сходятся, а YouTube менял нижнюю часть интерфейса не раз. Разумно держаться строгого варианта.

**Размер и длина строки** [мнение/практика — единой нормы нет]

- 2–4 слова на экране одновременно, одна строка, максимум две. https://www.opus.pro/blog/youtube-shorts-caption-subtitle-best-practices · https://bakecut.com/en/blog/shorts-subtitle-guide/
- Кегль на кадре шириной 1080: в разных руководствах от 60 до 110 px. https://blitzcutai.com/blog/best-caption-size-youtube-shorts-2026 · https://captionlabs.in/blog/caption-readability-vertical-video
- Ширина строки — до 80–88% кадра; жирный шрифт без засечек с обводкой или подложкой.

**Сколько людей смотрит без звука**

- [исследование, N=5 616 взрослых в США] Verizon Media и Publicis Media, 2019: 69% смотрят видео без звука в общественных местах, 25% — дома; 80% говорят, что с субтитрами скорее досмотрят. Это опрос, не замер, и не про YouTube. https://www.forbes.com/sites/tjmccue/2019/07/31/verizon-media-says-69-percent-of-consumers-watching-video-with-sound-off/
- [мнение/практика] «85% видео смотрят без звука» — Digiday, 2016, самоотчёты издателей о Facebook, где видео запускалось беззвучно. К Shorts не относится. https://digiday.com/media/silent-world-facebook-video/
- [официальные данные] Google, внутренние данные, август 2016: более 95% видео на YouTube смотрят со звуком. Старо, но это единственная цифра от самой площадки. https://www.thinkwithgoogle.com/_qs/documents/11580/Create_with_Google_-_Skippable_in-stream_2021.pdf
- [исследование, Kantar для TikTok, 2022] 88% пользователей TikTok называют звук важной частью просмотра. https://ads.tiktok.com/business/en/blog/tiktok-creative-ultimate-guide
- Свежей официальной цифры «сколько Shorts смотрят без звука» нет.
- [исследование, N=334 видео, 8 каналов] 3Play Media и Discovery Digital Networks: видео с субтитрами получили на 7,32% больше просмотров, в первые 14 дней — на 13,48%. Это обычные видео и загружаемые (не вшитые) субтитры; заказчик — продавец субтитров. https://www.3playmedia.com/case-studies/discovery-digital-networks/

**Что из этого следует**

- Положение субтитров выбираем по геометрии кадра, а не по «статистике» — её нет.
- Низ кадра (ниже 1248 px) занят интерфейсом сильнее всего. «Субтитры снизу» в Shorts на деле означают «ниже середины», а не у нижнего края.
- Верх допустим, если текст ниже 288 px от края и стоит вплотную к герою.
- Одна строка, 2–4 слова, одно и то же место во всей серии.

## F. Русскоязычная аудитория и США

- [исследование, Mediascope в пересказе СМИ] Дневная аудитория YouTube в России упала с примерно 56 млн (январь 2024) до 21–23 млн (конец 2025 — 2026); месячная — 67 млн в декабре 2025 против 89 млн в 2024. Источники расходятся в деталях и в том, чьи это цифры (Mediascope или «Родная речь»). https://telesputnik.ru/materials/trends/news/youtube-soxranil-dnevnuyu-auditoriyu-v-224-mln-celovek-v-rossii · https://ppc.world/articles/auditoriya-devyati-krupneyshih-socsetey-v-rossii-v-2024-godu-issledovaniya-i-cifry/ · https://axdigital.ru/blog/rore-mediapotreblenie-platformy-2026/
- [официальные данные] С марта 2022 реклама и монетизация для зрителей в России приостановлены; в августе 2024 отключены аккаунты AdSense с Россией в качестве страны. Подтверждения статуса на 2026 год я не нашёл. https://www.fontanka.ru/2024/08/12/73947389/ · https://skillbox.ru/media/code/google-soobshchil-rossiyskim-polzovatelyam-o-prekrashchenii-monetizatsii/
- Данных о том, что русскоязычные и американские зрители по-разному реагируют на обложки или положение субтитров, я не нашёл. Нет и цифр о просмотре без звука в России.
- [мнение/практика] Русские слова в среднем длиннее, поэтому на русской версии в строке субтитров и на обложке слов меньше при том же кегле. Текст обложки для каждого языка пишется отдельно, картинка одна.

## Что делаем мы

### 1. Обложка: эпизод про мандарин и серия

1. Картинка 1080×1920, загружаем как свою обложку (Studio или API после обработки). Нет кнопки — выбираем кадр в приложении и пишем текст там.
2. Основа — самый сильный кадр эпизода из исходных картинок: герой замер с наполовину очищенным мандарином и косится в сторону, «попался». Над мандарином видно облачко брызг.
3. Лицо и мандарин крупно, в середине кадра: между 650 и 1350 px по высоте. Так кадр переживёт обрезку карточки и до 2:3, и до 4:5.
4. Текст — 2–3 слова заглавными, в верхней полосе (320–650 px), кегль 130–160 px. Не повторяет название и не выдаёт ответ. Варианты: «ТАЙКОМ НЕ ВЫЙДЕТ» или «ВСЕ УЗНАЮТ»; для английского — «CAN'T HIDE IT» или «EVERYONE WILL KNOW». Формулировку выбирает владелец.
5. Ниже 1400 px — ничего важного. По vidIQ, вне ленты поверх обложки лежит интерфейс YouTube; на полке Shorts это название внизу карточки (моё наблюдение, цифры в источниках нет).
6. Цвет: оранжевый мандарин на сине-бирюзовом фоне, текст белый с тёмной обводкой. Цель — читаемость на маленькой карточке, а не «кислотность»: данные не показывают, что насыщенность даёт просмотры.
7. Серия: один шаблон на все выпуски — тот же герой, тот же шрифт и место текста, один предмет выпуска и его цвет фона. Русская и английская обложки отличаются только текстом.
8. Первый кадр ролика делаем почти таким же, как обложка: в ленте обложку не увидят, там работает только он.

### 2. Субтитры и компоновка кадра

- Оставляем субтитры наверху и делаем это стандартом серии. Довода «снизу лучше» в данных нет, а нижняя треть кадра занята интерфейсом.
- Раскладка кадра 1080×1920 по высоте:

| Полоса, px | Доля высоты | Что там |
|---|---|---|
| 0–288 | 0–15% | Пустой спокойный фон: здесь поиск и меню YouTube |
| 300–560 | 16–29% | Субтитры: одна строка, 2–3 слова (до 4 коротких), максимум две строки; кегль 80–100 px, ширина до 840 px по центру, обводка или подложка |
| 580–900 | 30–47% | Голова и лицо героя |
| 900–1240 | 47–65% | Руки с предметом, целиком, по центру |
| 1250–1920 | 65–100% | Ничего важного: торс, стол. Здесь название, канал, кнопки |

- Справа — 190 px без важных деталей. Шаблон Google даёт эту полосу по всей высоте; сами кнопки (лайк, комментарии) стоят в нижней половине экрана — это моё наблюдение интерфейса, цифры в источниках нет. Поэтому строке субтитров в верхней полосе разрешаем 840 px по центру; если держаться шаблона буквально — 700 px. Проверить один раз на телефоне.
- Субтитры стоят на одном месте весь ролик и во всех выпусках, вплотную над головой героя: так глазам ближе всего от текста к лицу и предмету.
- Свои данные вместо чужих: через 8–10 выпусков сравнить в Studio «остались смотреть» и удержание. Если захочется проверить «ниже середины» — сделать 3–4 выпуска с полосой 1000–1240 px и предметом на уровне подбородка, сравнить те же цифры.

### 3. Что говорить модели, которая рисует картинки

В каждый запрос на картинку добавлять блок (на английском модели понимают точнее):

```
Vertical 9:16 image. Medium shot of the character from the waist up, camera at eye level,
character centered horizontally, placed low in the frame with lots of headroom.
Layout from top to bottom:
- top 30% of the frame: empty, calm, softly blurred plain background (wall or sky),
  no objects, no patterns, no bright light sources. Reserved for captions.
- 30% to 47%: the character's head and face. The top of the head stays below the 30% line.
- 47% to 65%: both hands holding the {object} at chest level, fully visible, not cropped.
- bottom 35%: only the torso or tabletop. No hands, no props, nothing important.
Keep the right 18% of the frame free of important details in the lower half.
No text, letters, numbers, captions, logos, watermarks or interface elements in the image.
```

Для оживления картинки добавить:

```
Locked camera, no zoom. The character stays in place: the head never rises into the top 30%
of the frame, the hands and the {object} stay between the chest and the chin.
```

Модели плохо держат проценты, поэтому ещё три правила:

- Просить простыми словами то же самое: «много воздуха над головой, герой в нижней части кадра» — это срабатывает надёжнее цифр.
- Перед оживлением накладывать на картинку маску зон (верх 288, низ 672, право 192, полоса субтитров 300–560) и смотреть. Лицо или руки задевают полосу — картинку не берём.
- Если голова слишком высоко — не перерисовывать, а уменьшить картинку и сдвинуть вниз, дорисовав фон сверху. Это бесплатно и быстро.

## На что реальных данных не нашлось

- Влияние положения субтитров (верх, центр, низ) на удержание и просмотры — надёжных замеров нет.
- Какой стиль обложки работает именно для Shorts — замеров нет, A/B-тест YouTube для Shorts не даёт.
- ИИ-обложка против кадра из ролика — данных нет.
- Доля просмотров Shorts без звука — официальной свежей цифры нет.
- Официальные размеры зон интерфейса обычной ленты Shorts — YouTube не публикует.
- Доля просмотров из ленты именно у Shorts — есть только 61,54% по всем видео (Metricool) и «99,9%» со слов одного автора.
- Отличия русскоязычной и американской аудитории в реакции на обложки и субтитры — данных нет.
- Первоисточники (справка и блог YouTube, отчёт Metricool) я не открывал: сеть сессии для них закрыта.

## Источники

**YouTube и Google**
- https://support.google.com/youtube/answer/72431 — справка «Add custom thumbnails» (не открывалась, по пересказам)
- https://support.google.com/youtube/answer/16391400 — справка «A/B test titles & thumbnails»
- https://support.google.com/youtube/answer/14328491 — справка о раскрытии изменённого и синтетического контента
- https://support.google.com/youtube/answer/1311392 — правила монетизации, «inauthentic content»
- https://blog.youtube/news-and-events/youtube-studio-custom-thumbnail-updates/ — блог YouTube, 24.07.2026
- https://blog.youtube/creator-and-artist-stories/youtube-shorts-deep-dive/ — блог YouTube, 28.01.2025, Sherman и Hoyos
- https://blog.youtube/news-and-events/disclosing-ai-generated-content — блог YouTube, 18.03.2024
- https://developers.google.com/youtube/data/revision_history — история изменений Data API (14.09.2026, 03.11.2026)
- https://developers.google.com/youtube/data/reference/rest/v3/thumbnails/set — `thumbnails.set`
- https://www.thinkwithgoogle.com/_qs/documents/11580/Create_with_Google_-_Skippable_in-stream_2021.pdf — данные Google о звуке, 2016

**Новости о запуске обложек Shorts**
- https://www.tubefilter.com/2026/07/24/youtube-shorts-custom-thumbnails-neal-mohan-feature-update/
- https://www.tubefilter.com/2026/11/25/youtube-shorts-thumbnails-all-creators/
- https://www.netinfluencer.com/youtube-opens-custom-shorts-thumbnails-to-all-creators/
- https://techbriefly.com/2026/11/25/youtube-enables-custom-shorts-thumbnails-for-all-creators/
- https://www.searchenginejournal.com/youtube-rolls-out-new-shorts-thumbnail-editing-features/526162/ — сентябрь 2024
- https://www.searchenginejournal.com/youtube-explains-how-shorts-algorithm-works/494953/ — август 2023
- https://quasa.io/ru/stories/youtube-otkryl-oblozhki-shorts-vsem-avtoram-i-razreshil-menyat-ih-pozzhe
- https://www.builtbyfoundry.io/blog/youtube-shorts-custom-thumbnails-2026-5-checks
- https://cut.pro/en/blog/youtube-shorts-custom-thumbnail-everyone-2026
- https://vidiq.com/blog/post/youtube-shorts-custom-thumbnails/
- https://youmind.com/blog/how-to-change-youtube-shorts-thumbnail-and-size-guide
- https://byso.online/blog/youtube-shorts-thumbnail-size

**API: сообщения разработчиков**
- https://github.com/DayMoonDevelopment/post-for-me/issues/420
- https://github.com/gitroomhq/postiz-app/pull/2295
- https://github.com/Oghenefega/ClipFlow/issues/460

**Замеры**
- https://metricool.com/youtube-shorts-algorithm/ · https://metricool.com/press-release-youtube-study-2026/ · https://www.tubefilter.com/2026/08/03/youtube-shorts-long-form-study-metricool/
- https://vidiq.com/research/youtube-thumbnail-study/
- https://1of10.com/research/youtube-thumbnails
- https://www.searchenginejournal.com/do-faces-help-youtube-thumbnails-heres-what-the-data-says/563944/
- https://eden.so/blog/what-makes-a-good-youtube-thumbnail/
- https://about.netflix.com/en/news/the-power-of-a-picture
- https://joyspace.ai/thumbnails-for-shorts-ab-test-results
- https://ripclip.org/youtube-shorts-analytics-explained

**Субтитры и внимание**
- https://onlinelibrary.wiley.com/doi/10.1002/acp.70262 — Li, 2026, N=211
- https://dl.acm.org/doi/abs/10.1145/3025453.3025772 — Kurzhals и др., 2017, N=40
- https://studenttheses.uu.nl/handle/20.500.12932/46814 — дипломная работа, Утрехт
- https://www.researchgate.net/publication/5633533_The_central_fixation_bias_in_scene_viewing_Selecting_an_optimal_viewing_position_independently_of_motor_bases_and_image_feature_distributions
- https://tapescribe.com/blog/video-captions-best-practices-2026
- https://dev.to/clamper_ai/how-ai-caption-styles-affect-watch-time-and-engagement-409i
- https://dev.to/clamper_ai/why-burned-in-captions-double-your-short-video-watch-time-402j
- https://www.opus.pro/blog/youtube-shorts-caption-subtitle-best-practices
- https://bakecut.com/en/blog/shorts-subtitle-guide/
- https://blitzcutai.com/blog/best-caption-size-youtube-shorts-2026
- https://captionlabs.in/blog/caption-readability-vertical-video

**Зоны интерфейса**
- https://adchecklab.com/articles/youtube-shorts-safe-area-dimensions
- https://www.somake.ai/blog/youtube-shorts-aspect-ratio
- https://www.revid.ai/youtube-shorts-safe-zone
- https://kreatli.com/safe-zone-checker/youtube-safe-zone-checker
- https://clear-cortex.com/insights/youtube-shorts-safe-zones
- https://reformat.video/tools/youtube-shorts-safe-zone
- https://filmscribe.ai/en/tools/youtube-shorts-safe-zone
- https://clipugc.com/tools/youtube-shorts-safe-zone

**Звук**
- https://www.forbes.com/sites/tjmccue/2019/07/31/verizon-media-says-69-percent-of-consumers-watching-video-with-sound-off/
- https://digiday.com/media/silent-world-facebook-video/
- https://ads.tiktok.com/business/en/blog/tiktok-creative-ultimate-guide
- https://www.3playmedia.com/case-studies/discovery-digital-networks/

**Правила**
- https://www.isthisclickbait.com/blog/youtube-clickbait-policy/
- https://talhaaslan.com/en/blog/youtube-altered-or-synthetic-content-label-when-disclosure-is-required/

**Россия**
- https://telesputnik.ru/materials/trends/news/youtube-soxranil-dnevnuyu-auditoriyu-v-224-mln-celovek-v-rossii
- https://ppc.world/articles/auditoriya-devyati-krupneyshih-socsetey-v-rossii-v-2024-godu-issledovaniya-i-cifry/
- https://axdigital.ru/blog/rore-mediapotreblenie-platformy-2026/
- https://www.fontanka.ru/2024/08/12/73947389/
- https://skillbox.ru/media/code/google-soobshchil-rossiyskim-polzovatelyam-o-prekrashchenii-monetizatsii/
