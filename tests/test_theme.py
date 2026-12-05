"""Club colour designs keep the original contrast and leave the Saar-Fighters design unchanged."""
import colorsys
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import club_profile  # noqa: E402
import theme  # noqa: E402


def lightness(value):
    value = value.lstrip("#")
    return colorsys.rgb_to_hls(*(int(value[i:i + 2], 16) / 255 for i in (0, 2, 4)))[1]


class ThemeTests(unittest.TestCase):
    def tearDown(self):
        theme._state["theme"] = None

    def test_every_profile_theme_exists(self):
        self.assertEqual(set(club_profile.THEMES), set(theme.THEMES))

    def test_olive_is_the_unchanged_original(self):
        theme.set_theme("olive")
        sheet = "background:#25281f;color:#c3d6a2;border:1px solid #ffffff;"
        self.assertEqual(theme.recolor(sheet), sheet)

    def test_other_designs_keep_lightness_and_neutral_colours(self):
        for name in ("blue", "red", "graphite"):
            theme.set_theme(name)
            for original in ("#25281f", "#c3d6a2", "#46513d", "#c3b48b"):
                changed = theme.color(original)
                self.assertNotEqual(changed, original)
                self.assertAlmostEqual(lightness(changed), lightness(original), delta=0.01)
            self.assertEqual(theme.color("#ffffff"), "#ffffff")
            self.assertEqual(theme.color("#8f4671"), "#8f4671")

    def test_saar_fighters_keep_olive_and_new_clubs_default_to_blue(self):
        self.assertEqual(club_profile.SAAR_FIGHTERS.theme, "olive")
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            (folder / "club.json").write_text('{"version": 1, "name": "TSV", "theme": "neon"}')
            self.assertEqual(club_profile.load(folder).theme, club_profile.DEFAULT_THEME)
            (folder / "club.json").write_text('{"version": 1, "name": "TSV", "theme": "red"}')
            profile = club_profile.load(folder)
            self.assertEqual(profile.theme, "red")
            self.assertEqual(club_profile.to_json(profile)["theme"], "red")


if __name__ == "__main__":
    unittest.main()
