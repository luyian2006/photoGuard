"""File/UI-independent comparison of text regions and sensitive candidates.

Attribution is a diagnostic clue under a specified IoU threshold, not proof of a
causal failure: splitting/merging of text lines can also change the matches.
"""
import unicodedata

import cv2
import numpy as np

from .rules import suggest, SENSITIVE_TYPES, apply_region_rules

SENSITIVE = SENSITIVE_TYPES


def polygon_iou(a, b):
    a, b = np.asarray(a, np.float32), np.asarray(b, np.float32)
    if a.ndim != 2 or b.ndim != 2 or len(a) < 3 or len(b) < 3:
        return 0.0
    intersection, _ = cv2.intersectConvexConvex(a, b)
    union = cv2.contourArea(a) + cv2.contourArea(b) - intersection
    return max(0.0, min(1.0, float(intersection / union))) if union > 0 else 0.0


def match_regions(truth, predictions, threshold=0.5, same_category=False):
    """Deterministic descending-IoU greedy matching; each item used at most once."""
    edges = []
    for ti, target in enumerate(truth):
        for pi, pred in enumerate(predictions):
            if same_category and target["category"] != pred["category"]:
                continue
            overlap = polygon_iou(target.get("polygon", target.get("corners")),
                                  pred.get("polygon", pred.get("corners")))
            if overlap >= threshold:
                edges.append((-overlap, ti, pi))
    used_t, used_p, matches = set(), set(), []
    for negative_iou, ti, pi in sorted(edges):
        if ti not in used_t and pi not in used_p:
            used_t.add(ti)
            used_p.add(pi)
            matches.append({"truth_index": ti, "prediction_index": pi, "iou": -negative_iou})
    return matches, [i for i in range(len(truth)) if i not in used_t], [i for i in range(len(predictions)) if i not in used_p]


def edit_distance(expected, actual):
    """Levenshtein distance, Unicode code points, O(min(m,n)) auxiliary space."""
    if len(expected) < len(actual):
        expected, actual = actual, expected
    row = list(range(len(actual) + 1))
    for i, char in enumerate(expected, 1):
        next_row = [i]
        for j, other in enumerate(actual, 1):
            next_row.append(min(row[j] + 1, next_row[-1] + 1, row[j - 1] + (char != other)))
        row = next_row
    return row[-1]


def ratios(tp, fp, fn):
    return {"tp": tp, "fp": fp, "fn": fn,
            "precision": tp / (tp + fp) if tp + fp else None,
            "recall": tp / (tp + fn) if tp + fn else None,
            "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None}


def recognition_pair(expected, actual):
    norm_expected = unicodedata.normalize("NFKC", expected)
    norm_actual = unicodedata.normalize("NFKC", actual)
    return {"exact": int(expected == actual), "edits": edit_distance(expected, actual),
            "characters": len(expected), "normalized_exact": int(norm_expected == norm_actual),
            "normalized_edits": edit_distance(norm_expected, norm_actual),
            "normalized_characters": len(norm_expected)}


def analyze(regions, predictions, threshold=0.5, student_pattern=None, sensitive_enabled=True):
    truth = [r for r in regions if not r.get("ignore", False)]
    ignored = [r for r in regions if r.get("ignore", False)]
    proposed = [{**p, "polygon": p.get("corners", p.get("polygon"))} for p in predictions]
    matches, missing, extra = match_regions(truth, proposed, threshold)
    # Only unmatched predictions are suppressed by ignored GT, so ignored areas
    # cannot steal matches from valid targets.
    suppressed = [i for i in extra if any(polygon_iou(proposed[i]["polygon"], r["polygon"]) >= threshold for r in ignored)]
    extra = [i for i in extra if i not in suppressed]
    recognition = {key: 0 for key in ("pairs", "exact", "edits", "characters", "normalized_exact", "normalized_edits", "normalized_characters")}
    errors = []
    matched_by_truth = {}
    for match in matches:
        ti, pi = match["truth_index"], match["prediction_index"]
        matched_by_truth[ti] = pi
        expected, actual = truth[ti].get("text", ""), proposed[pi].get("text", "")
        recognition["pairs"] += 1
        pair = recognition_pair(expected, actual)
        for key, value in pair.items():
            recognition[key] += value
        if not pair["exact"]:
            errors.append({"kind": "recognition_difference", "truth_id": truth[ti].get("id", f"truth_{ti}"),
                           "prediction_id": proposed[pi].get("id", f"prediction_{pi}"), "iou": match["iou"],
                           "expected_text": expected, "actual_text": actual, "edits": pair["edits"]})
    for ti in missing:
        errors.append({"kind": "text_unmatched", "truth_id": truth[ti].get("id", f"truth_{ti}"), "expected_text": truth[ti].get("text", "")})
    for pi in extra:
        errors.append({"kind": "extra_text_region", "prediction_id": proposed[pi].get("id", f"prediction_{pi}"), "actual_text": proposed[pi].get("text", "")})

    sensitive = None
    oracle = None
    if sensitive_enabled:
        sensitive = {}
        oracle = {}
        oracle_regions=apply_region_rules([{**r,"bbox":r.get("bbox") or [min(p[0] for p in r["polygon"]),min(p[1] for p in r["polygon"]),max(p[0] for p in r["polygon"]),max(p[1] for p in r["polygon"])]} for r in truth],student_pattern)
        for category in SENSITIVE:
            target = [r for r in truth if r["category"] == category]
            candidate = [{**p, "category": category} for p in proposed
                         if category in {h["category"] for h in p.get("hits", [])}]
            paired, missed_t, unmatched_p = match_regions(target, candidate, threshold)
            ignored_p = [i for i in unmatched_p if any(polygon_iou(candidate[i]["polygon"], r["polygon"]) >= threshold for r in ignored)]
            sensitive[category] = {**ratios(len(paired), len(unmatched_p) - len(ignored_p), len(missed_t)),
                                   "ignored_predictions": len(ignored_p)}
            for ti in missed_t:
                target_region = target[ti]
                original_ti = next(i for i, item in enumerate(truth) if item is target_region)
                pi = matched_by_truth.get(original_ti)
                if pi is None:
                    clue = "localization_or_segmentation"
                elif unicodedata.normalize("NFKC", target_region.get("text", "")) != unicodedata.normalize("NFKC", proposed[pi].get("text", "")):
                    clue = "recognition_related"
                else:
                    clue = "rule_or_policy"
                errors.append({"kind": "sensitive_miss", "category": category,
                               "truth_id": target_region.get("id", f"truth_{original_ti}"),
                               "clue": clue, "expected_text": target_region.get("text", ""),
                               "actual_text": proposed[pi].get("text", "") if pi is not None else None})
            for pi in unmatched_p:
                if pi not in ignored_p:
                    errors.append({"kind": "sensitive_false_positive", "category": category,
                                   "prediction_id": candidate[pi].get("id", f"prediction_{pi}"), "actual_text": candidate[pi]["text"]})
            # Oracle isolates rules using trusted text, with the exact same region
            # granularity. Student pattern remains opt-in, including in references.
            tp = fp = fn = 0
            for r,classified in zip(truth,oracle_regions):
                hit = category in {h["category"] for h in classified["hits"]}
                positive = r["category"] == category
                tp += int(hit and positive)
                fp += int(hit and not positive)
                fn += int(not hit and positive)
            oracle[category] = ratios(tp, fp, fn)
    return {"ocr_detection": {**ratios(len(matches), len(extra), len(missing)), "ignored_predictions": len(suppressed)},
            "manual_only_categories": {category: sum(r.get("category")==category for r in truth)
                                       for category in ()},
            "automatic_evaluation_categories": list(SENSITIVE),
            "recognition": recognition, "sensitive": sensitive, "rules_on_reference_text": oracle,
            "matches": matches, "errors": errors}
