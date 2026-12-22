"""Experimental student candidates anchored to explicit fields, not school lengths."""
import re
import unicodedata

LABEL = r'(?:学\s*号|Student\s+(?:ID|Number|No\.?))'
FIELD = re.compile(r'^\s*' + LABEL + r'(?:\s*:\s*|\s+)(.*?)\s*$', re.I)
LABEL_ONLY = re.compile(r'^\s*' + LABEL + r'\s*:?\s*$', re.I)
NEXT_FIELD = re.compile(r'\s+(?=(?:姓名|电话|手机|订单号|交易号|运单号|年份|班级|专业|Name|Phone|Order\s+ID)\s*:)', re.I)


def norm(value):
    return unicodedata.normalize('NFKC', value)


def valid(value, school_pattern=None):
    # A bounded token guard, not a universal length policy. No guessing O/0,
    # joining across whitespace, or recognizing isolated identifiers.
    if not re.fullmatch(r'[A-Za-z0-9]+(?:[-_][A-Za-z0-9]+)*', value) or len(value) > 64:
        return False
    if not re.search(r'\d', value):
        return False
    if value.lower() in ('unknown', 'none', 'null', 'n/a') or re.fullmatch(r'(?:19|20)\d{2}', value):
        return False
    if re.fullmatch(r'1[3-9]\d{9}', value):
        return False
    return school_pattern is None or re.fullmatch(school_pattern, value) is not None


def direction(label, value):
    a, b = label['bbox'], value['bbox']
    ah, bh = max(1,a[3]-a[1]), max(1,b[3]-b[1])
    overlap = max(0,min(a[3],b[3])-max(a[1],b[1])) / min(ah,bh)
    if overlap >= .6 and 0 <= b[0]-a[2] <= max(ah,bh)*6:
        return 'right'
    width = max(1,min(a[2]-a[0],b[2]-b[0]))
    overlap = max(0,min(a[2],b[2])-max(a[0],b[0])) / width
    if overlap >= .7 and 0 <= b[1]-a[3] <= max(ah,bh)*2:
        return 'below'
    return None


def blocked(label, value, regions, relation):
    a,b=label['bbox'],value['bbox']
    for other in regions:
        if other is label or other is value:
            continue
        c=other['bbox']
        if relation=='right' and a[2] <= c[0] < b[0] and min(b[3],c[3])>max(b[1],c[1]):
            return True
        if relation=='below' and a[3] <= c[1] < b[1] and min(b[2],c[2])>max(b[0],c[0]):
            return True
    return False


def hits_by_region(regions, school_pattern=None):
    """Return NFKC spans and optional label IDs, with mutual unique geometry.

    No calibrated privacy probability is assigned. Four-digit years and mobile
    formats are intentionally withheld even with a student field; some genuine
    school identifiers may therefore require a future optional profile.
    """
    hits=[[] for _ in regions]
    links=[]
    for index,region in enumerate(regions):
        text=norm(region.get('text',''))
        match=FIELD.fullmatch(text)
        if match:
            raw=match.group(1)
            value=NEXT_FIELD.split(raw,maxsplit=1)[0].strip()
            if valid(value,school_pattern):
                start=match.start(1)+len(raw)-len(raw.lstrip())
                hits[index].append({'category':'student_id','span':[start,start+len(value)],
                    'reason':'实验明确学号字段和值；不依赖学校统一长度',
                    'experimental':True,'evidence':'explicit_student_field'})
        if not LABEL_ONLY.fullmatch(text):
            continue
        candidates=[]
        for target,item in enumerate(regions):
            if index==target or not valid(norm(item.get('text','')).strip(),school_pattern):
                continue
            relation=direction(region,item)
            if relation and not blocked(region,item,regions,relation):
                candidates.append(target)
        if len(candidates)==1:
            links.append((index,candidates[0]))
    for label,target in links:
        if sum(t==target for _,t in links)!=1:
            continue
        # Other explicit field labels in this candidate's same row/column make
        # a student association ambiguous, even if the student label is closer.
        value=regions[target]
        other_field=False
        for i,item in enumerate(regions):
            if i in (label,target):
                continue
            text=norm(item.get('text','')).strip()
            if re.fullmatch(r'(?:电话|手机|订单号|交易号|运单号|年份|Phone|Order\s+ID)\s*:?',text,re.I) and direction(item,value):
                other_field=True
        if other_field:
            continue
        raw=norm(value.get('text',''))
        start=len(raw)-len(raw.lstrip())
        hits[target].append({'category':'student_id','span':[start,len(raw.rstrip())],
            'reason':'实验明确学号标签与唯一相邻值；不依赖学校统一长度',
            'context_region_id':regions[label].get('id'),'experimental':True,
            'evidence':'unique_adjacent_student_field'})
    return hits
