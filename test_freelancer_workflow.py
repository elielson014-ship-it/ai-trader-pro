"""Offline tests for the public, no-data VERA bookmark."""
import ast
import unittest
from pathlib import Path

class LauncherTests(unittest.TestCase):
    def test_launcher(self):
        source=Path(__file__).with_name("app.py").read_text(encoding="utf-8")
        tree=ast.parse(source)
        self.assertIn("https://ai-freelancer-pro.effervescentcoach16.chatgpt.site",source)
        self.assertIn("st.link_button",source)
        self.assertNotIn("st.secrets",source)
        self.assertNotIn("st.text_input",source)
        self.assertFalse(any(isinstance(x,ast.ImportFrom) and x.module=="supabase" for x in tree.body))

if __name__=="__main__":
    unittest.main()
