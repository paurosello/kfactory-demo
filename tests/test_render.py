import unittest

from app.render import notes_html


class RenderTest(unittest.TestCase):
    def test_markdown(self):
        self.assertEqual(notes_html("Sold in **boxes**."), "<p>Sold in <strong>boxes</strong>.</p>")

    def test_empty(self):
        self.assertEqual(notes_html(""), "")

    def test_raw_html_is_escaped(self):
        html = notes_html('<script>alert(1)</script>\n\nok <b onclick="x">b</b>')
        self.assertNotIn("<script", html)
        self.assertNotIn("<b ", html)
        self.assertIn("&lt;script&gt;", html)


if __name__ == "__main__":
    unittest.main()
