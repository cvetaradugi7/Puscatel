# -*- coding: utf-8 -*-
"""Универсальный модуль умного поиска: метаданные .exe + транслит + раскладка."""
import re, ctypes
from ctypes import wintypes as W

_ver = ctypes.WinDLL("version")
_ver.GetFileVersionInfoSizeW.argtypes = [W.LPCWSTR, ctypes.POINTER(W.DWORD)]
_ver.GetFileVersionInfoSizeW.restype = W.DWORD
_ver.GetFileVersionInfoW.argtypes = [W.LPCWSTR, W.DWORD, W.DWORD, ctypes.c_void_p]
_ver.GetFileVersionInfoW.restype = W.BOOL
_ver.VerQueryValueW.argtypes = [ctypes.c_void_p, W.LPCWSTR, ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(W.UINT)]
_ver.VerQueryValueW.restype = W.BOOL


def exe_info(path):
    """Читает FileDescription и ProductName из заголовка .exe без сторонних библиотек."""
    if not path.lower().endswith(".exe"):
        return ""
    dummy = W.DWORD(0)
    size = _ver.GetFileVersionInfoSizeW(path, ctypes.byref(dummy))
    if not size:
        return ""
    buf = ctypes.create_string_buffer(size)
    if not _ver.GetFileVersionInfoW(path, 0, size, buf):
        return ""
    ptr = ctypes.c_void_p()
    length = W.UINT(0)
    langs = ["040904b0", "040904e4", "041904b0", "041904e3", "000004b0"]
    if _ver.VerQueryValueW(buf, r"\VarFileInfo\Translation", ctypes.byref(ptr), ctypes.byref(length)) and length.value >= 4:
        arr = ctypes.cast(ptr, ctypes.POINTER(W.WORD))
        langs.insert(0, "%04x%04x" % (arr[0], arr[1]))
    parts = []
    for lang in dict.fromkeys(langs):
        for field in ("FileDescription", "ProductName"):
            sub = r"\StringFileInfo\%s\%s" % (lang, field)
            if _ver.VerQueryValueW(buf, sub, ctypes.byref(ptr), ctypes.byref(length)) and length.value > 1:
                val = ctypes.wstring_at(ptr, length.value - 1).strip()
                if val and val not in parts:
                    parts.append(val)
        if parts:
            break
    return " ".join(parts)


_RU = "йцукенгшщзхъфывапролджэячсмитьбю."
_EN = "qwertyuiop[]asdfghjkl;'zxcvbnm,./"
_TO_EN = str.maketrans(_RU, _EN)
_TO_RU = str.maketrans(_EN, _RU)

_PHON = (
    ("ай", "i"), ("ей", "a"), ("ой", "oy"), ("уи", "wi"), ("дж", "j"),
    ("кс", "x"), ("кв", "qu"), ("ш", "sh"), ("щ", "sh"), ("ч", "ch"),
    ("ж", "zh"), ("ю", "yu"), ("я", "ya"), ("ё", "e"), ("ы", "i"),
    ("э", "e"), ("й", "y"), ("ц", "c"), ("у", "u"), ("к", "k"),
    ("е", "e"), ("н", "n"), ("г", "g"), ("з", "z"), ("х", "h"),
    ("ф", "f"), ("в", "v"), ("а", "a"), ("п", "p"), ("р", "r"),
    ("о", "o"), ("л", "l"), ("д", "d"), ("с", "s"), ("м", "m"),
    ("и", "i"), ("т", "t"), ("б", "b"), ("ь", ""), ("ъ", ""),
)


def expand_query(q):
    """Генерирует варианты запроса: оригинал, раскладка и фонетическая латиница."""
    q = q.lower().strip()
    if not q:
        return []
    res = {q, q.translate(_TO_EN), q.translate(_TO_RU)}
    ph = q
    for ru, en in _PHON:
        ph = ph.replace(ru, en)
    res.add(ph)
    if len(ph) >= 3:
        for a, b in (("f", "ph"), ("v", "w"), ("i", "ay"), ("i", "ea"), ("i", "ee"), ("e", "a"), ("k", "c")):
            if a in ph:
                res.add(ph.replace(a, b))
    elif "f" in ph:
        res.add(ph.replace("f", "ph"))
    return [x for x in res if x]


def match_score(variants, hay, name):
    """Возвращает оценку совпадения (0 = не найдено, выше = точнее)."""
    best = 0
    initials = "".join(w[0] for w in re.split(r"[^a-zа-яё0-9]+", name) if w)
    for v in variants:
        if name.startswith(v):
            best = max(best, 100)
        elif v in name:
            best = max(best, 80)
        elif v in hay:
            best = max(best, 60)
        elif len(v) >= 2 and initials.startswith(v):
            best = max(best, 50)
    return best
