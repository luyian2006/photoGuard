import re


def features(s):
    shape = (
        "^"
        + "".join(
            "9"
            if c.isdigit()
            else "A"
            if c.isupper()
            else "a"
            if c.islower()
            else " "
            if c.isspace()
            else "."
            for c in s.strip()
        )
        + "$"
    )
    return {shape[i : i + n]: 1 for n in range(2, 7) for i in range(len(shape) - n + 1)}


def predict(s, model):
    if not re.fullmatch(r"[A-Za-z0-9 .,/'#-]{4,100}", s.strip()):
        return None
    scores = {
        c: b + sum(weights.get(k, 0) for k in features(s))
        for c, (b, weights) in model.items()
    }
    best = max(scores, key=scores.get)
    if best != "other" and scores[best] - scores["other"] >= 0:
        return best
