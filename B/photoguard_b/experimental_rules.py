"""Opt-in dev candidate. Never imported by production OCR or C adapters."""
import re
import unicodedata

from . import rules
from . import student_context

RULE_VERSION = 'candidate-2.2.0-dev3'
ORDER_LABEL = r'订单号(?:码)?|订单编号|交易号|交易编号|交易流水号|运单号(?:码)?|快递单号|物流单号'
ORDER_VALUE = re.compile(r'[A-Za-z0-9][A-Za-z0-9-]{5,39}')
ORDER_FIELD = re.compile(r'(?:^|[\s;；|])(?:' + ORDER_LABEL + r')[\s:：]*([A-Za-z0-9][A-Za-z0-9-]*)(?=$|[\s;；|])')
KNOWN_LABEL = re.compile(r'\s*(?:' + rules.ALL_LABELS + '|' + ORDER_LABEL + r'|年龄|性别|与本人关系|二寸照片)[\s:：]*', re.I)
FORM_LABEL = re.compile(r'\s*(?:' + rules.ALL_LABELS + '|' + ORDER_LABEL +
                        r'|性别|年龄|关系|与本人关系|民族|婚姻状况|学历|职务|出生年月|二寸照片|照片|'
                        r'Name\s+of(?:\s+[A-Za-z]+)*)[\s:：]*', re.I)


def is_field_label(value):
    return bool(FORM_LABEL.fullmatch(value))


def normalized(text):
    return unicodedata.normalize('NFKC', text)


def is_order(value):
    return bool(ORDER_VALUE.fullmatch(value) and re.search(r'\d', value))


def relation(label, value):
    a, b = label['bbox'], value['bbox']
    ah, bh = max(1, a[3]-a[1]), max(1, b[3]-b[1])
    overlap = max(0, min(a[3], b[3])-max(a[1], b[1])) / min(ah, bh)
    if overlap >= .6 and 0 <= b[0]-a[2] <= max(ah, bh)*10:
        return 'right'
    horizontal = max(0, min(a[2], b[2])-max(a[0], b[0])) / max(1, min(a[2]-a[0], b[2]-b[0]))
    if horizontal >= .7 and 0 <= b[1]-a[3] <= max(ah, bh)*2:
        return 'below'
    return None


def apply_region_rules(regions, student_pattern=None):
    output = rules.apply_region_rules(regions, student_pattern)
    for item in output:
        item['hits'] = [dict(hit) for hit in item['hits']]
        if is_field_label(normalized(item.get('text',''))):
            # A field header is not a person's value, even if inherited v2
            # associates it with a nearby name label or parses English "Name".
            item['hits'] = [h for h in item['hits'] if h['category'] != 'person_name']
        for match in ORDER_FIELD.finditer(normalized(item.get('text', ''))):
            if is_order(match.group(1)):
                item['hits'].append({'category': 'other_sensitive', 'reason': '实验订单/交易/运单字段覆盖',
                                     'span': list(match.span(1)), 'experimental': True})
    # Only unique row/column candidates; intervening fields block propagation.
    for label in output:
        text = normalized(label.get('text', ''))
        if re.fullmatch(r'\s*(?:' + ORDER_LABEL + r')[\s:：]*', text):
            category, valid = 'other_sensitive', is_order
        elif re.fullmatch(r'\s*(?:' + rules.FIELDS['person_name'] + r')[\s:：]*', text, re.I):
            category = 'person_name'
            valid = lambda value: rules.field_value_valid('person_name', value)
        else:
            continue
        candidates = []
        for item in output:
            value = normalized(item.get('text', '')).strip()
            if item is label or is_field_label(value) or not valid(value):
                continue
            direction = relation(label, item)
            if not direction:
                continue
            # Any intermediate region, including another label, makes this ambiguous.
            a, b = label['bbox'], item['bbox']
            blocked = False
            for other in output:
                if other is label or other is item:
                    continue
                c = other['bbox']
                if direction == 'right':
                    blocked |= (a[2] <= c[0] < b[0] and min(b[3], c[3]) > max(b[1], c[1]))
                else:
                    blocked |= (a[3] <= c[1] < b[1] and min(b[2], c[2]) > max(b[0], c[0]))
            if not blocked:
                candidates.append(item)
        if len(candidates) == 1:
            item = candidates[0]
            if not any(h['category'] == category for h in item['hits']):
                item['hits'].append({'category': category, 'reason': '实验唯一相邻行列字段关联',
                                     'span': [0, len(normalized(item.get('text', '')))],
                                     'context_region_id': label.get('id'), 'experimental': True})
    student_hits = student_context.hits_by_region(output, student_pattern)
    for index, item in enumerate(output):
        # Replace inherited student hits with the explicit-context policy.
        item['hits'] = [h for h in item['hits'] if h['category'] != 'student_id'] + student_hits[index]
        item.update(rule_version=RULE_VERSION, sensitive_type=item['hits'][0]['category'] if item['hits'] else None)
    return output
