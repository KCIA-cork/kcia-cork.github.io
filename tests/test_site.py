"""완성된 홈페이지 점검 (python build.py 다음에 실행).  python tests/test_site.py"""
import json
import re
import sys
import unittest
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplitfrom build import OUT  # noqa: E402

PAGES = [p for p in OUT.rglob("*.html") if "admin" not in p.parts]


sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import build  # noqa: E402


class Doc(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.tags = []
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


def exists(url):
    p = OUT / unquote(urlsplit(url).path).lstrip("/")
    return (p / "index.html").is_file() if url.split("?")[0].split("#")[0].endswith("/") else p.is_file()


class Site(unittest.TestCase):
    def setUp(self):
        self.docs = {p.relative_to(OUT).as_posix(): p.read_text(encoding="utf-8") for p in PAGES}
        self.real = {k: v for k, v in self.docs.items() if "site.css" in v}

    def test_internal_links_and_files(self):
        bad = [(k, a.get(n)) for k, v in self.docs.items() for _, a in Doc(v).tags for n in ("href", "src")
               if (a.get(n) or "").startswith("/") and not exists(a[n])]
        self.assertEqual(bad, [])

    def test_structure(self):
        self.assertGreaterEqual(len(self.real), 26)
        for k, v in self.real.items():
            tags = Doc(v).tags
            with self.subTest(k):
                self.assertEqual(sum(t == "h1" for t, _ in tags), 1)
                self.assertTrue(all(a.get("alt") for t, a in tags if t == "img"))
                self.assertNotIn(" style=", v)
                lv = [int(t[1]) for t, _ in tags if re.fullmatch("h[1-4]", t)]
                self.assertTrue(all(b - a <= 1 for a, b in zip(lv, lv[1:])), lv)

    def test_titles_and_descriptions_are_unique(self):
        for pat in (r"<title>(.*?)</title>", r'<meta name="description" content="(.*?)"'):
            got = [re.search(pat, v)[1] for k, v in self.real.items() if k != "404.html"]
            self.assertEqual(len(got), len(set(got)))

    def test_no_internal_notes(self):
        for k, v in self.docs.items():
            for word in ("확인 필요", "TODO", "초안", "ACCOUNT"):
                self.assertNotIn(word, v, k)

    def test_old_addresses(self):
        m = json.loads((OUT / "old-links.json").read_text(encoding="utf-8"))
        for u in [*m["posts"].values(), *m["boards"].values()]:
            self.assertTrue(exists(u), u)
        self.assertEqual(len(m["posts"]), 6)
        for old in ("ab01", "ab05", "rg01"):
            self.assertTrue(exists(f"/page/{old}/"))
        self.assertTrue(exists("/public/download/입회신청서_2026년기준.docx"))

    def test_certification_notice(self):
        v = self.docs["certification/rules/index.html"]
        for f in ("certification-criteria-20251015.pdf", "certification-regulation-20250509.pdf"):
            self.assertIn(f, v)
        for word in ("800,000원", "2,728,000원", "이의신청", "공평성 보장 방침"):
            self.assertIn(word, v)
        self.assertFalse([k for k, d in self.docs.items() if "심의위원회" in d])

    def test_members_only_data_is_not_public(self):
        """저장소와 완성된 홈페이지 어디에도 회원 전용 자료 파일이 없어야 한다."""
        root = Path(__file__).resolve().parent.parent
        names = [p.name for d in (root / "content", root / "static", root / "member") for p in d.rglob("*") if p.is_file()]
        self.assertFalse([n for n in names if re.search("정관|명부|회원사|임원|인증업체|bylaws", n)])
        if "members/area/index.html" not in self.docs:
            self.assertFalse((OUT / "member.js").exists())

    def test_home_sections_in_order(self):
        v = self.docs["index.html"]
        marks = ['class="hero"', 'class="wrap paths"', 'class="wrap block layers"', 'class="wrap block areas"',
                 'class="training"', "home-news", 'class="wrap block story"', 'class="tint contact"', 'class="wrap related"']
        at = [v.index(m) for m in marks]
        self.assertEqual(at, sorted(at))
        for f in ("play.jpg", "story-harvest.jpg", "story-lay.jpg"):
            self.assertIn(f, v)
        for f in ("membership-application-2026", "certification-application", "15mm 이상", "50mm 이상"):
            self.assertIn(f, v)

    def test_every_charter_business_has_a_page(self):
        """정관 제4조 1~6호의 가~바 항목 30개가 분야 페이지에 빠짐없이 있다."""
        want = {"policy": 5, "research": 5, "education": 2, "members": 2, "promotion": 1,
                "standard": 4, "industry": 5, "sustainability": 6}
        total = 0
        for slug, n in want.items():
            v = self.docs[f"work/{slug}/index.html"]
            self.assertIn("정관 제4조", v, slug)
            got = len(re.findall(r'<li class="biz">', v))
            self.assertEqual(got, n, slug)
            self.assertIn("mailto:", v, slug)
            total += got
        self.assertEqual(total, 30)

    def test_menu_covers_business_areas(self):
        v = self.docs["index.html"]
        menu = v[v.index('<ul class="menu">'):v.index("</nav>")]
        names = ["협회 소개", "정책·협력", "조사·자료", "교육", "회원", "홍보·행사", "표준·인증", "산업진흥", "지속가능경영"]
        at = [menu.index(f">{n}<") for n in names]
        self.assertEqual(at, sorted(at))

    def test_education_is_not_advertised_as_open(self):
        v = self.docs["work/education/index.html"]
        self.assertIn("준비 중", v)

    def test_business_pages_have_body_materials_and_figures(self):
        for slug in ("policy", "research", "education", "members", "promotion", "standard", "industry", "sustainability"):
            v = self.docs[f"work/{slug}/index.html"]
            self.assertIn("참여하는 방법", v, slug)
            self.assertIn("관련 자료", v, slug)
            self.assertIn("&amp;body=", v, slug)
        self.assertIn('class="flow"', self.docs["work/standard/index.html"])
        self.assertIn('class="cycle"', self.docs["work/sustainability/index.html"])
        self.assertIn("한국임업진흥원", self.docs["work/research/index.html"])
        self.assertIn("업무협약", self.docs["work/policy/index.html"])

    def test_course_is_not_published_while_closed(self):
        """교육 공개 조건(인정 여부, 교안 동의)이 정해지기 전에는 교육 화면과 문항을 만들지 않는다."""
        self.assertNotIn("edu/index.html", self.docs)
        self.assertNotIn("edu/verify/index.html", self.docs)
        self.assertFalse(any('id="course"' in v for v in self.docs.values()))

    def test_course_stays_closed_without_retention_period(self):
        """보유 기간을 정하지 않으면 open 을 켜도 교육 화면을 만들지 않는다."""
        member = {"project": "p"}
        self.assertFalse(build.edu_open({"edu": {"open": True}}, member))

    def test_images_reserve_space(self):
        bad = [(k, a.get("src")) for k, v in self.real.items() for t, a in Doc(v).tags
               if t == "img" and not (a.get("width") and a.get("height"))]
        self.assertEqual(bad, [])

    def test_long_pages_have_contents(self):
        for k in ("certification/index.html", "certification/rules/index.html"):
            tags = Doc(self.docs[k]).tags
            ids = {a["id"] for t, a in tags if t == "h2" and a.get("id")}
            links = {unquote(a["href"][1:]) for t, a in tags if t == "a" and a.get("href", "").startswith("#") and a["href"] != "#main"}
            with self.subTest(k):
                self.assertGreaterEqual(len(ids), 3)
                self.assertEqual(links, ids)

    def test_group_pages_have_side_menu(self):
        for k in ("about/greeting/index.html", "members/join/index.html", "notice/index.html"):
            with self.subTest(k):
                self.assertIn('class="side-menu"', self.docs[k])
        self.assertNotIn('class="side-menu"', self.docs["index.html"])

    def test_short_three_column_table_stays_a_table(self):
        v = self.docs["certification/rules/index.html"]
        self.assertIn('class="cols3"', v)

    def test_sitemap(self):
        locs = re.findall("<loc>https://cork.or.kr(.*?)</loc>", (OUT / "sitemap.xml").read_text(encoding="utf-8"))
        self.assertTrue(locs and all(exists(u) for u in locs))


if __name__ == "__main__":
    unittest.main()
