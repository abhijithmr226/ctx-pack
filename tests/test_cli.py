import tempfile
import unittest
from pathlib import Path
from ctx_pack.cli import build_bundle, redact_secrets


class TestCtxPack(unittest.TestCase):
    def test_redacts_secrets(self):
        fake = "OPENAI=sk-proj-1234567890abcdefghijklmnop GH=ghp_1234567890abcdefghij"
        out, n = redact_secrets(fake)
        self.assertEqual(n, 2)
        self.assertNotIn("sk-proj-1234", out)
        self.assertIn("[REDACTED_OPENAI_KEY]", out)
        self.assertIn("[REDACTED_GITHUB_TOKEN]", out)

    def test_skips_env_and_respects_xml(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p / ".env").write_text("SECRET=123", encoding="utf-8")
            (p / "app.py").write_text("print('hello')", encoding="utf-8")
            bundle, tok_map, total, _ = build_bundle(p, fmt="xml")
            self.assertIn("app.py", tok_map)
            self.assertNotIn(".env", tok_map)
            self.assertIn('<file path="app.py"', bundle)
            self.assertGreater(total, 0)

    def test_token_budget_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p / "a.py").write_text("x" * 400, encoding="utf-8")
            (p / "b.py").write_text("y" * 400, encoding="utf-8")
            _, tok_map, total, _ = build_bundle(p, max_tokens=150)
            self.assertEqual(len(tok_map), 1)
            self.assertLessEqual(total, 150)


if __name__ == "__main__":
    unittest.main()
