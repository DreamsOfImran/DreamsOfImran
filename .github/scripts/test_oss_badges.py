import unittest
from oss_badges import badge, update, START, END


class T(unittest.TestCase):
    def test_badge_escapes_and_styles(self):
        b = badge("kubernetes-sigs/kind")
        self.assertIn("badge/kubernetes--sigs-kind-326CE5", b)
        self.assertIn("logo=github", badge("a_b/c-d"))
        self.assertIn("badge/a__b-c--d-", badge("a_b/c-d"))

    def test_update_replaces_only_block(self):
        r = f"top\n{START}\nold\n{END}\nbottom"
        out = update(r, ["derailed/k9s"])
        self.assertTrue(out.startswith("top\n") and out.endswith("\nbottom"))
        self.assertNotIn("old", out)
        self.assertIn("derailed/k9s", out)

    def test_update_needs_markers(self):
        with self.assertRaises(ValueError):
            update("no markers", ["derailed/k9s"])


if __name__ == "__main__":
    unittest.main()
