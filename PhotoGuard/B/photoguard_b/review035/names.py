import re, unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def plausible(s):
    s = unicodedata.normalize("NFKC", s).strip(" .,:：·")
    han = re.findall(r"[一-鿿]", s)
    if re.fullmatch(r"[一-鿿 ·]{2,9}", s) and 2 <= len(han) <= 4:
        return True
    if not re.fullmatch(r"[A-Za-zÀ-ÖØ-öø-ÿ一-鿿 .,’'·-]+", s):
        return False
    words = re.findall(r"[A-Za-zÀ-ÖØ-öø-ÿ]+", s)
    return bool(
        words
        and 2 <= sum(map(len, words)) <= 36
        and len(words) <= 5
        and len(han) <= 4
        and (han or len(words) >= 2 or words[0][0].isupper() or len(words[0]) >= 4)
    )
