"""Conservative candidate rules. Matching a format does not prove privacy."""
import re
import unicodedata
from datetime import date

RULE_VERSION = "2.0.0"
SENSITIVE_TYPES = ("phone", "email", "student_id", "person_name", "address", "id_number", "bank_account", "other_sensitive")

CATEGORIES = SENSITIVE_TYPES + ("ordinary", "uncertain")
PHONE = re.compile(r"(?<![A-Za-z0-9_])(?:\+?86[ -]?)?1[3-9][0-9](?:[ -]?[0-9]){8}(?![A-Za-z0-9_])")
EMAIL = re.compile(r"(?<![A-Za-z0-9_.+-])[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?)+")

FIELDS = {
    "person_name": r"姓名|联系人|收件人|收货人|持卡人|申请人姓名|Name",
    "address": r"通讯地址|联系地址|家庭住址|收货地址|收件地址|居住地址|住址|地址|Address",
    "id_number": r"身份证号(?:码)?|公民身份号码|证件号码|证件号|护照号码|护照号",
    "bank_account": r"银行卡号|银行账号|银行账户|收款账号|收款账户|账户号码|账号",
    "other_sensitive": r"出生日期|生日|密码|口令|验证码|就诊号|病历号|患者编号",
    "student_id": r"学号",
}
ALL_LABELS = "|".join(f"(?:{v})" for v in FIELDS.values())
FIELD_VALUE = {k: re.compile(r"(?:^|[\s:：,，;；])(?:" + v + r")[\s:：]*([^\n;；|]{1,100})", re.I) for k,v in FIELDS.items()}


def valid_identity(value):
    """Mainland 18-char ID syntax, plausible birth date and checksum; no identity lookup."""
    if not re.fullmatch(r"[1-9][0-9]{16}[0-9Xx]", value):
        return False
    try:
        born=date(int(value[6:10]),int(value[10:12]),int(value[12:14]))
        if born > date.today() or born.year < 1900:
            return False
    except ValueError:
        return False
    total=sum(int(n)*w for n,w in zip(value[:17],(7,9,10,5,8,4,2,1,6,3,7,9,10,5,8,4,2)))
    return value[-1].upper()=="10X98765432"[total%11]


def valid_luhn(value):
    if not re.fullmatch(r"[0-9]{12,19}",value) or len(set(value))==1:
        return False
    digits=[int(c) for c in value][::-1]
    return sum(n if i%2==0 else (n*2-9 if n*2>9 else n*2) for i,n in enumerate(digits))%10==0


def field_value_valid(category,value):
    value=value.strip()
    if not value or re.fullmatch(r"[_\-—.\s]+",value):
        return False
    if category=="person_name":
        return bool(re.fullmatch(r"[\u4e00-\u9fff·]{2,12}|[A-Za-z][A-Za-z .'-]{1,59}",value)) and value not in ("姓名","联系人","无","未知","不详","测试资料")
    if category=="address":
        return len(value)>=5 and bool(re.search(r"省|市|区|县|镇|乡|村|街|路|号|室|楼|Street|Road|Avenue",value,re.I))
    if category=="id_number":
        compact=re.sub(r"[ -]","",value)
        return valid_identity(compact) or bool(re.fullmatch(r"[A-Za-z][A-Za-z0-9]{6,11}",compact))
    if category=="bank_account":
        compact=re.sub(r"[ -]","",value)
        return valid_luhn(compact) or bool(re.fullmatch(r"[A-Za-z0-9]{6,32}",compact) and re.search(r"[A-Za-z]",compact) and re.search(r"[0-9]",compact))
    if category=="other_sensitive":
        return bool(re.search(r"[0-9A-Za-z\u4e00-\u9fff]",value)) and len(value)>=2
    return False


def suggest(text, student_pattern=None, context=""):
    """Return all format matches; student IDs are disabled without an agreed pattern."""
    normalized = unicodedata.normalize("NFKC", text)
    hits = []
    for category, pattern, reason in (
        ("phone", PHONE, "中国大陆手机号格式候选"),
        ("email", EMAIL, "邮箱格式候选"),
    ):
        for match in pattern.finditer(normalized):
            hits.append({"category": category, "reason": reason, "span": list(match.span())})
    if student_pattern and "学号" in normalized + context:
        for match in re.finditer(student_pattern, normalized):
            hits.append({"category": "student_id", "reason": "约定学号格式及学号上下文", "span": list(match.span())})
    for category, pattern in FIELD_VALUE.items():
        if category=="student_id":
            continue
        for match in pattern.finditer(normalized):
            raw=match.group(1)
            # Avoid consuming the next form field on the same OCR line.
            value=re.split(r"\s+(?:"+ALL_LABELS+r")[\s:：]",raw,maxsplit=1,flags=re.I)[0].strip()
            if field_value_valid(category,value):
                offset=match.start(1)+len(raw)-len(raw.lstrip())
                hits.append({"category":category,"reason":"字段标签及内容格式候选（不保证隐私判断正确）","span":[offset,offset+len(value)]})
    for match in re.finditer(r"(?<![A-Za-z0-9])[1-9][0-9]{16}[0-9Xx](?![A-Za-z0-9])",normalized):
        if valid_identity(match.group()) and not any(h["category"]=="id_number" and h["span"]==list(match.span()) for h in hits):
            hits.append({"category":"id_number","reason":"18位身份证格式、出生日期及校验位通过；未验证身份","span":list(match.span())})
    return hits


def apply_region_rules(regions,student_pattern=None):
    """Classify text; permit a separate immediately-left field label in same row.

    Geometry gates reject distant/right-side labels and avoid unrestricted page
    context. This is an intentionally narrow heuristic, not general NER.
    """
    output=[]
    for region in regions:
        item={**region}
        item.setdefault("text", "")
        hits=suggest(item["text"],student_pattern=student_pattern)
        box=item["bbox"]; height=max(1,box[3]-box[1])
        for category, pattern in FIELDS.items():
            if any(h["category"]==category for h in hits):
                continue
            if category=="student_id" and not student_pattern:
                continue
            for label in regions:
                if label is region or not re.fullmatch(r"\s*(?:"+pattern+r")[\s:：]*",unicodedata.normalize("NFKC",label.get("text","")),re.I):
                    continue
                lb=label["bbox"]; lh=max(1,lb[3]-lb[1])
                overlap=max(0,min(box[3],lb[3])-max(box[1],lb[1]))/min(height,lh)
                if overlap<.6 or not 0<=box[0]-lb[2]<=max(height,lh)*6:
                    continue
                text=unicodedata.normalize("NFKC",item["text"]).strip()
                good=bool(re.fullmatch(student_pattern,text)) if category=="student_id" else field_value_valid(category,text)
                if good:
                    hits.append({"category":category,"reason":"同一行左侧字段标签及内容格式候选","span":[0,len(unicodedata.normalize('NFKC',item['text']))],"context_region_id":label.get("id")})
                    break
        item.update(hits=hits,sensitive_type=hits[0]["category"] if hits else None,rule_version=RULE_VERSION)
        output.append(item)
    return output
