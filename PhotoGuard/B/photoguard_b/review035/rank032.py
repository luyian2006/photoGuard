import re, unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent
from .shape import features


def clean(s):
    return unicodedata.normalize("NFKC", s).strip()


LABEL = re.compile(
    r"(?:姓名|签名|经办人|负责人|持卡人|申请人|收件人|联系人|签收人|(?<![a-z])(?:full name|passenger|holder|signed by|recipient|attn|name|mr|mrs|ms|dr)\b)[\s:#.：-]*",
    re.I,
)
WORD = r"[A-Za-zÀ-ÖØ-öø-ÿ]+(?:['’\-][A-Za-zÀ-ÖØ-öø-ÿ]+)*"
VALUE = re.compile(
    r"(?:[一-鿿](?:\s*[一-鿿]){1,3}|" + WORD + r"(?:[ .,·/]+" + WORD + r"){0,4})"
)
# Surname/given name on tickets and surname, initials.
TICKET = re.compile(
    r"(?<![A-Za-z])"
    + WORD
    + r"\s*[/,]\s*"
    + WORD
    + r"(?:[. ]+[A-Za-z]\.?)?(?![A-Za-z])"
)


def context(s):
    s = clean(s)
    return bool(
        TICKET.search(s) or any(VALUE.match(s, m.end()) for m in LABEL.finditer(s))
    )


def vector(text):
    s = clean(text)
    f = features(s)
    s = s.casefold()
    f.update(
        {"char:" + s[i : i + n]: 1 for n in (1, 2, 3) for i in range(len(s) - n + 1)}
    )
    f.update({"word:" + t: 1 for t in re.findall("[a-z]+", s)})
    return f
