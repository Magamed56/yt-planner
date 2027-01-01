"""Библиотека программных видеоприёмов для вертикальных роликов 1080×1920 (Pillow + numpy + ffmpeg, всё офлайн и бесплатно).

Собрана из того, что уже сработало в выпусках 01-orbit, 02-reindeer, 03-grapes, 05-santa-code и 06-nose.
Что где лежит и как вызывать — в README.md рядом. Подключение из скрипта выпуска (запуск с python3 -I):

    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))      # папка shorts/
    from fx import core, particles
"""
from . import core, diagram, freeze, hud, keyframes, light, loop, parallax, particles, reveal, sound, split, zoom  # noqa: F401
