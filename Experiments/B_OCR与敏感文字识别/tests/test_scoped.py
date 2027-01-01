import unittest

from photoguard_b.review044.scoped import filter_display


def row(key, text, box, hits=()):
    return dict(id=key, text=text, bbox=box, hits=hits)


def pick(region, reason="短中文以姓氏开头"):
    return dict(region, detectionType="疑似姓名", matchReason=reason)


def select(rows, picks, *, direct=(), people=()):
    page = dict(regions=rows, display=dict(detections=direct))
    return filter_display(page, dict(detections=picks), people)["detections"]


class ScopedSurnameTests(unittest.TestCase):
    def test_surname_requires_context_unless_independently_recognized(self):
        value = row("n", "库晓宁", [100, 30, 190, 62])
        result = pick(value)
        self.assertEqual(select([value], [result]), [])
        for name in ("姓名：", "项目负责人", "班主任"):
            anchor = row("a", name, [10, 30, 90, 62])
            self.assertEqual(select([anchor, value], [result]), [result])
        self.assertEqual(select([value], [result], people={"n"}), [result])
        self.assertEqual(select([value], [result], direct=[result]), [result])

    def test_no_spill_below_filled_label(self):
        anchor = row("a", "姓名", [10, 30, 70, 60])
        name = row("n", "王小明", [80, 30, 180, 60])
        public = row("p", "江南风光", [10, 68, 100, 100])
        self.assertEqual(select([anchor, name, public], [pick(name), pick(public)]), [pick(name)])

    def test_form_headers_and_vertical_photo_fragments(self):
        rows = [row(str(i), text, [20 + 130*i, 10, 115 + 130*i, 40])
                for i, text in enumerate(("健康状况", "学历", "简历", "与本人关系", "年龄"))]
        rows.extend(row(f"p{i}", char, [20, 100+30*i, 40, 125+30*i])
                    for i, char in enumerate("二寸照片"))
        inline = row("value", "姓名：周宁", [200, 200, 350, 230])
        picks = [pick(r, "字段相邻值或续行") for r in rows]
        named = pick(inline, "字段和值同一行")
        self.assertEqual(select(rows + [inline], picks + [named]), [named])
