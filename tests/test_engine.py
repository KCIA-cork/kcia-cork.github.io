"""글 변환 기능 시험.  python tests/test_engine.py"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from build import inline, markdown  # noqa: E402


class Markdown(unittest.TestCase):
    def test_blocks(self):
        self.assertEqual(markdown("## 제목"), "<h2>제목</h2>")
        self.assertEqual(markdown("# 큰 제목"), "<h2>큰 제목</h2>")
        self.assertEqual(markdown("한 줄\n두 줄\n\n새 문단"), "<p>한 줄<br>두 줄</p>\n<p>새 문단</p>")
        self.assertEqual(markdown("> 인용"), "<blockquote><p>인용</p></blockquote>")

    def test_lists(self):
        self.assertEqual(markdown("- 가\n- 나\n  - 다\n- 라"), "<ul><li>가</li><li>나<ul><li>다</li></ul></li><li>라</li></ul>")
        self.assertEqual(markdown("1. 가\n\n2. 나"), "<ol><li>가</li><li>나</li></ol>")
        self.assertEqual(markdown("- 가\n1. 나"), "<ul><li>가</li></ul>\n<ol><li>나</li></ol>")
        self.assertEqual(markdown("설명\n- 가"), "<p>설명</p>\n<ul><li>가</li></ul>")

    def test_table(self):
        h = markdown("| 가 | 나 |\n|---|---|\n| 1 | **2** |")
        self.assertIn('<th scope="col">가</th>', h)
        self.assertIn("<td><strong>2</strong></td>", h)

    def test_links(self):
        self.assertEqual(inline("[안내](/a/)"), '<a href="/a/">안내</a>')
        self.assertIn('href="/uploads/a(1).pdf"', inline("[파일](/uploads/a(1).pdf)"))
        self.assertIn('src="/uploads/a%20b.png"', inline("![사진](</uploads/a b.png>)"))
        self.assertIn('href="mailto:office@cork.or.kr"', inline("office@cork.or.kr로 보내 주세요"))
        self.assertTrue(inline("(https://a.kr/b?x=1&y=2)").startswith('(<a href="https://a.kr/b?x=1&amp;y=2"'))
        self.assertEqual(inline("**[굵게](/a/)**"), '<strong><a href="/a/">굵게</a></strong>')

    def test_emphasis_keeps_plain_characters(self):
        self.assertEqual(inline("2 * 3 * 4"), "2 * 3 * 4")
        self.assertEqual(inline("file_name_here"), "file_name_here")
        self.assertEqual(inline(r"\*별표\*"), "*별표*")

    def test_dates_are_not_list_numbers(self):
        self.assertEqual(markdown("2026. 1. 5. 접수\n2026. 2. 3. 심사"), "<p>2026. 1. 5. 접수<br>2026. 2. 3. 심사</p>")

    def test_addresses_next_to_korean(self):
        self.assertIn('href="https://cork.or.kr"', inline("https://cork.or.kr에서 확인"))
        self.assertIn('href="https://a.kr/x"', inline('"https://a.kr/x"'))
        self.assertIn('href="https://www.forest.go.kr"', inline("[산림청](www.forest.go.kr)"))
        self.assertEqual(inline("*중요*합니다"), "<em>중요</em>합니다")

    def test_broken_address_does_not_stop_build(self):
        self.assertIn('href="#"', inline("[안내](http://[주소)"))
        self.assertIn("<a", inline("[안내](https://a.kr？x)") + "<a")

    def test_unsafe_input_is_blocked(self):
        self.assertNotIn("<script", markdown("<script>alert(1)</script>"))
        self.assertIn('href="#"', inline("[x](javascript:alert)"))
        self.assertNotIn('" onerror', inline('![a" onerror="x](/a.png)'))


if __name__ == "__main__":
    unittest.main()
