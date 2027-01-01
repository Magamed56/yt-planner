"""Настоящий штрихкод для выпуска: цифры → полоски (UPC-A и EAN-13) и обратно — проверка, что нарисованное читается.

Номера служебные, чужого товара за ними нет:
  RU — EAN-13 с началом 20 (диапазон 20–29 — внутренние коды магазина);
  EN — UPC-A с началом 4 (коды для внутренних нужд магазина).
"""
import numpy as np

L = ["0001101", "0011001", "0010011", "0111101", "0100011", "0110001", "0101111", "0111011", "0110111", "0001011"]
R = ["".join("10"[int(c)] for c in s) for s in L]
G = [s[::-1] for s in R]
PARITY = ["LLLLLL", "LLGLGG", "LLGGLG", "LLGGGL", "LGLLGG", "LGGLLG", "LGGGLL", "LGLGLG", "LGLGGL", "LGGLGL"]   # первая цифра EAN-13
N = 95                               # модулей в коде: 3 + 42 + 5 + 42 + 3


def check_digit(body):
    """Контрольная цифра для 11 (UPC-A) или 12 (EAN-13) цифр: справа налево веса 3, 1, 3, 1…"""
    s = sum(int(c) * (3 if i % 2 == 0 else 1) for i, c in enumerate(reversed(body)))
    return str((10 - s % 10) % 10)


CODES = {"ru": "201234567890", "en": "41234567890"}
CODES = {k: v + check_digit(v) for k, v in CODES.items()}        # ru 2012345678903 · en 412345678903


def modules(digits):
    """95 модулей: 1 — чёрный, 0 — белый."""
    assert digits[-1] == check_digit(digits[:-1]), f"неверная контрольная цифра: {digits}"
    d = digits.zfill(13)             # UPC-A — это EAN-13 с нулём впереди, полосы те же
    left = "".join({"L": L, "G": G}[p][int(c)] for c, p in zip(d[1:7], PARITY[int(d[0])]))
    bits = "101" + left + "01010" + "".join(R[int(c)] for c in d[7:]) + "101"
    return np.array([int(b) for b in bits], dtype=np.float32)


def groups(digits):
    """Где стоят полоски каждой цифры: [(цифра, первый модуль, последний модуль + 1)]; у первой цифры EAN-13 своих полос
    нет — она спрятана в рисунке левой половины: (цифра, None, None)."""
    d = digits.zfill(13)
    out = [(c, 3 + 7 * i, 10 + 7 * i) for i, c in enumerate(d[1:7])] + [(c, 50 + 7 * i, 57 + 7 * i) for i, c in enumerate(d[7:])]
    return out if len(digits) == 12 else [(d[0], None, None)] + out


def decode(row):
    """Читает строку яркостей кадра (0–255) от светлого поля до светлого поля. Возвращает 13 цифр или None."""
    v = np.asarray(row, dtype=np.float32)
    dark = v < (v.min() + v.max()) / 2
    xs = np.flatnonzero(dark)
    if len(xs) < 30:
        return None
    a, b = xs[0], xs[-1] + 1
    m = (b - a) / N
    bits = "".join("1" if dark[int(a + (i + 0.5) * m)] else "0" for i in range(N))
    if bits[:3] != "101" or bits[45:50] != "01010" or bits[-3:] != "101":
        return None
    out, par = "", ""
    for i in range(6):
        s = bits[3 + 7 * i:10 + 7 * i]
        if s in L:
            out, par = out + str(L.index(s)), par + "L"
        elif s in G:
            out, par = out + str(G.index(s)), par + "G"
        else:
            return None
    for i in range(6):
        s = bits[50 + 7 * i:57 + 7 * i]
        if s not in R:
            return None
        out += str(R.index(s))
    if par not in PARITY:
        return None
    full = str(PARITY.index(par)) + out
    return full if full[-1] == check_digit(full[:-1]) else None


if __name__ == "__main__":
    for lang, c in CODES.items():
        row = np.pad(np.repeat(255 * (1 - modules(c)), 8), 60, constant_values=255)
        print(lang, c, "читается как", decode(row), "| цифр:", len(c))
