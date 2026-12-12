"""Regression checks for Note Editor formatting persistence and rendering."""

import json
import unittest

from internal.note_editor import read_note, render_document
from internal.utils.previews import markdown


class NoteFormattingTests(unittest.TestCase):
    def test_nested_font_sizes_render_without_markup_leaking(self):
        source = "[[size=32px]]dsddsd[[size=14px]]sd[[/size]][[/size]]"
        html = str(markdown(source))
        self.assertIn('<span style="font-size:32px">dsddsd<span style="font-size:14px">sd</span></span>', html)
        self.assertNotIn("[[size=", html)

    def test_mixed_nested_styles_render_and_escape_html(self):
        source = "[[color=#d32f2f]][[size=24px]]<script>bad</script>[[/size]][[/color]]"
        html = str(markdown(source))
        self.assertIn('style="color:#d32f2f"', html)
        self.assertIn('style="font-size:24px"', html)
        self.assertIn("&lt;script&gt;", html)
        self.assertNotIn("<script>", html)
        self.assertNotIn("[[", html)

    def test_background_and_alignment_values_are_constrained(self):
        html = str(markdown("[[background=#fff176]][[align=center]]Ready[[/align]][[/background]]"))
        self.assertIn("background-color:#fff176", html)
        self.assertIn("text-align:center", html)
        invalid = str(markdown("[[size=999px]]Bad[[/size]]"))
        self.assertNotIn("font-size:", invalid)
        self.assertNotIn("[[", invalid)

    def test_broken_or_over_nested_formatting_never_leaks_markers(self):
        for source in (
            "[[size=32px]]unfinished text",
            "[[size=32px]][[color=#123456]]crossed[[/size]][[/color]]",
            "[[size=32px]]" * 12 + "deep" + "[[/size]]" * 12,
        ):
            rendered = str(markdown(source))
            self.assertNotIn("[[", rendered)
            self.assertNotIn("[[/", rendered)

    def test_note_save_open_preview_preserves_nested_size_and_color(self):
        source = "[[size=32px]][[color=#1565c0]]Large[[size=14px]]small[[/size]][[/color]][[/size]]"
        saved = read_note(json.dumps({"version": 1, "blocks": [{"type": "text", "text": source}]}).encode())
        reopened = json.loads(saved)
        self.assertEqual(reopened["blocks"][0]["text"], source)
        preview = str(render_document(saved))
        self.assertIn('font-size:32px', preview)
        self.assertIn('font-size:14px', preview)
        self.assertIn('color:#1565c0', preview)
        self.assertNotIn("[[size=", preview)

    def test_table_insertion_control_is_removed(self):
        from pathlib import Path

        editor = Path(__file__).resolve().parents[1] / "static" / "note_editor.js"
        self.assertNotIn("Insérer un tableau", editor.read_text())
        self.assertNotIn('tr("Insert table")', editor.read_text())
        source = "| First | Second |\n| --- | --- |\n| A | B |"
        self.assertNotIn("<table>", str(markdown(source)))

    def test_browser_assets_are_allowlisted_and_expose_the_shared_api(self):
        from internal.note_editor import asset

        self.assertIn(b"window.NoteEditor", asset("editor.js"))
        self.assertIn(b'id="note-editor"', asset("embed.html"))
        with self.assertRaises(FileNotFoundError):
            asset("../../app.py")


if __name__ == "__main__":
    unittest.main()
