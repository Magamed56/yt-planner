"""Разделённый экран: две картинки одного ракурса и граница между ними, которая может ехать.

Выросло из сравнения «лето / зима» в выпуске про оленя (02-reindeer, eye-split.mp4): белая линия через зрачок,
лёгкая тень по обе стороны, зимняя половина въезжает справа и тормозит.
"""
from .core import WHITE, W, as_frames, divide, line_field, scale_of, track


def split_screen(a, b, n=None, pos=None, axis="x", tilt=0.0, line=6.0, color=WHITE, shade=16.0):
    """Сравнение двух состояний: a — слева (или сверху), b — справа (или снизу).

    a, b   картинки одного размера или потоки кадров (например, обе — с одинаковым наездом камеры);
    pos    где граница, в пикселях кадра 1080×1920: число или ключи [(кадр, x), …]. По умолчанию вторая половина
           въезжает справа и за 10 кадров встаёт посередине;
    axis   "x" — граница вертикальная, "y" — горизонтальная; tilt — наклон границы в градусах;
    line   толщина линии (0 — без линии), color — её цвет, shade — ширина тени по обе стороны от неё.
    Значки «солнце / снежинка» из выпуска сюда не входят — их кладёт core.place() или сборщик (overlays).
    """
    if pos is None:
        pos = [(0, W + 2 * line), (10, W / 2, "out")]
    dist = None
    for i, (fa, fb) in enumerate(zip(as_frames(a, n), as_frames(b, n))):
        if dist is None:
            if fa.shape != fb.shape:
                raise ValueError(f"картинки разного размера: {fa.shape} и {fb.shape}")
            k = scale_of(fa)
            dist = line_field(fa, axis, tilt)
        yield divide(fa, fb, dist(track(pos, i) * k), line * k, color, shade=shade * k)
