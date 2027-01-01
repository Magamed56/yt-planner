# 01-suitcase — «Куда исчезает твой чемодан в аэропорту?» (длинный, 16:9)

Пробный фрагмент 30 с: от стойки регистрации до сортировочной развилки. Видеоряд — Three.js (`scene/`), без картинок.

## Проверка фактов (по выдаче поиска, страницы целиком не открывались)

- На бирке — десятизначный номер («license plate»), он же в штрихкоде; по нему система аэропорта находит рейс:
  https://en.wikipedia.org/wiki/Bag_tag
- Бирку читают автоматические считыватели — рамка с лазерами или камерами вокруг ленты (360°), потому что бирка
  может лежать как угодно: https://en.wikipedia.org/wiki/Baggage_handling_system ,
  https://www.sick.com/at/en/w/blog-seamless-travel-atr-lector65x (производитель)
- Дальше по ленте сумки разводят отклонители/толкатели: https://en.wikipedia.org/wiki/Baggage_handling_system
- Хитроу, терминал 5: 18 км обычных лент и 8 км скоростной трассы, до 12 000 сумок в час:
  https://en.wikipedia.org/wiki/Heathrow_Terminal_5 ; досмотр — томографы, встроенные в систему:
  https://www.airport-technology.com/features/a-look-at-heathrows-new-3d-baggage-screening-technology-at-terminal-5/
- Скорость до 32 км/ч относится к тележкам в тоннеле между терминалами Хитроу, не к обычным лентам — во фрагменте
  скорость не называем.

## Полный ролик: факты (01.01.2027, по выдаче поиска; страницы не открывались)

- Накопитель ранних чемоданов: терминал 2 Чанги — до 2400 мест, автоматические краны ставят сумки в ячейки:
  https://www.warehouseautomation.ca/news/behind-the-scenes-look-at-the-new-fully-automated-baggage-storage-facility-in-singapore
- Не читается 2–3 % бирок (производитель BEUMER); такой чемодан идёт на пост ручного ввода, до двух минут на сумку (Siemens Logistics):
  https://www.beumergroup.com/knowledge/article/baggage-tag-video-coding-system ,
  https://siemens-logistics.com/en/news/stories/automated-fast-and-accurate-reading-bag-tags-within-seconds
- Старые бирки: сканер может прочесть старую вместо новой; риск невелик, поэтому в тексте «может»:
  https://thepointsguy.com/guide/lost-luggage-travel-tips
- Большие самолёты грузят контейнерами (ULD), многие узкофюзеляжные — россыпью вручную: https://en.wikipedia.org/wiki/Unit_load_device
- SITA Baggage IT Insights 2026 (данные 2025 года): 4,9 случая на 1000 пассажиров; около 75 % — задержка, около 20 % — повреждение,
  около 4 % — потеря; 39 % случаев — на пересадке: https://www.sita.aero/globalassets/docs/surveys--reports/sita_2026_it_baggage_report_digital.pdf ,
  https://aerospaceglobalnews.com/news/airlines-lose-6-3-billion-to-mishandled-baggage-sita/
  «Один на пять тысяч» — НАШ расчёт: 4,9 / 1000 × 4 % ≈ 1 / 5100.
- WorldTracer: больше 500 авиакомпаний и служб, около 2800 аэропортов: https://sita.aero/worldtracer
- Фото чемодана и контакты внутри — совет SITA и путеводителей: https://www.afar.com/magazine/why-you-should-put-your-contact-info-in-your-luggage
- Unclaimed Baggage (Скоттсборо, Алабама): ищут до трёх месяцев, потом компенсация; магазин покупает не глядя, на вес;
  платиновые часы Rolex оценены в 64 000 долларов (марку в ролике не называем): https://www.npr.org/2023/11/24/1214841411/luggage-lost-airlines-resale-unclaimed-baggage-alabama
- Сроки в тексте («до вылета пять часов», «сорок минут на пересадку») — пример истории, не статистика.
