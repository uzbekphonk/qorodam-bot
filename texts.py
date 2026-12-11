"""Bot matnlari — uch tilda: texts_uz.py (asosiy), texts_ru.py, texts_en.py.

Kod hamma joyda `texts.NOMI` deb murojaat qiladi; qaysi til ekanini joriy so'rov
(foydalanuvchi tanlagan til) belgilaydi. Ruscha yoki inglizcha faylda biror matn
bo'lmasa, o'zbekchasi olinadi.
"""
import contextvars
from contextlib import contextmanager

import texts_en
import texts_ru
import texts_uz

LANGS = ("uz", "ru", "en")
DEFAULT = "uz"
_MODULES = {"uz": texts_uz, "ru": texts_ru, "en": texts_en}
_cur = contextvars.ContextVar("qorodam_lang", default=DEFAULT)


def norm(lang) -> str:
    return lang if lang in _MODULES else DEFAULT


def guess(language_code) -> str:
    """Telegram ilovasi tilidan taxmin (foydalanuvchi hali tanlamagan bo'lsa)."""
    code = (language_code or "").lower()[:2]
    if code in ("ru", "uk", "be", "kk", "ky", "tg"):
        return "ru"
    if code == "uz":
        return "uz"
    if code:
        return "en"
    return DEFAULT


def set_lang(lang) -> None:
    _cur.set(norm(lang))


def get_lang() -> str:
    return _cur.get()


@contextmanager
def use(lang):
    """Vaqtincha boshqa tilda yozish (masalan, boshqa odamga xabar yuborishda)."""
    token = _cur.set(norm(lang))
    try:
        yield
    finally:
        _cur.reset(token)


def snow_title(title: str, is_group: bool) -> str:
    """Shaxsiy qor odam nomi bazada o'zbekcha saqlanadi ("Alining qor odami") — joriy tilga o'giramiz."""
    title = title or ""
    if is_group or not title.endswith(texts_uz.PRIVATE_SUFFIX):
        return title
    name = title[: -len(texts_uz.PRIVATE_SUFFIX)]
    return _module().private_title(name)


def _module():
    return _MODULES[_cur.get()]


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    m = _module()
    if hasattr(m, name):
        return getattr(m, name)
    return getattr(texts_uz, name)
