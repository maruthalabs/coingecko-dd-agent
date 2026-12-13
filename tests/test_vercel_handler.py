import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "vercel_index", Path(__file__).resolve().parents[1] / "api" / "index.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class TestHelpers(unittest.TestCase):
    def test_parse_token_ok(self):
        self.assertEqual(mod.parse_token("token=BONK"), ("BONK", None))

    def test_parse_token_missing_and_oversized(self):
        self.assertIsNotNone(mod.parse_token("")[1])
        self.assertIsNotNone(mod.parse_token("token=" + "x" * 101)[1])

    def test_classify(self):
        self.assertEqual(mod.classify("/", ""), "index")
        self.assertEqual(mod.classify("/api/dd", "token=BONK"), "api")
        self.assertEqual(mod.classify("/api/index", "token=BONK"), "api")
        self.assertEqual(mod.classify("/api/index", ""), "index")
        self.assertIsNone(mod.classify("/etc/passwd", ""))

    def test_rate_limiter(self):
        rl = mod.RateLimiter(limit=2, window=60)
        self.assertTrue(rl.allow("1.2.3.4", now=0))
        self.assertTrue(rl.allow("1.2.3.4", now=1))
        self.assertFalse(rl.allow("1.2.3.4", now=2))
        self.assertTrue(rl.allow("5.6.7.8", now=2))
        self.assertTrue(rl.allow("1.2.3.4", now=61))


if __name__ == "__main__":
    unittest.main()
