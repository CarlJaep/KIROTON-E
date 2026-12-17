import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from analyze_images import analyze_shirt


class GarmentAnalysisTests(unittest.TestCase):
    def test_color_and_angled_sleeve_fit(self):
        silhouette = Image.new("L", (320, 320))
        ImageDraw.Draw(silhouette).polygon(
            [(128, 22), (94, 28), (58, 67), (20, 145), (75, 175),
             (76, 290), (244, 290), (245, 175), (300, 145), (262, 67),
             (226, 28), (192, 22), (181, 32), (139, 32)], fill=255)
        expected_mask = np.array(silhouette) > 0
        cases = [
            ((23, 22, 25), (230, 230, 230), False),
            ((23, 22, 25), (148, 89, 41), False),
            ((24, 35, 66), (45, 45, 45), False),
            ((31, 31, 31), (39, 39, 39), False),
            ((222, 216, 212), (26, 26, 26), False),
            ((222, 216, 212), (245, 245, 245), False),
            ((23, 22, 25), (255, 255, 255), True),
        ]
        for color, backdrop, transparent in cases:
            with self.subTest(color=color, backdrop=backdrop, transparent=transparent):
                with tempfile.TemporaryDirectory() as directory:
                    output = Path(directory)
                    rgba = Image.new("RGBA", silhouette.size, (*backdrop, 0 if transparent else 255))
                    rgba.paste((*color, 255), (0, 0, *silhouette.size), silhouette)
                    path = output / "shirt.png"
                    rgba.save(path)
                    profile = analyze_shirt(path, None, output, .64, True, "synthetic")

                    self.assertEqual(profile["median_srgb"], list(color))
                    with Image.open(output / "fabric.png") as fabric:
                        np.testing.assert_array_equal(np.median(np.asarray(fabric), axis=(0, 1)), color)
                    with Image.open(output / "shirt-mask.png") as mask:
                        actual_mask = np.asarray(mask) > 0
                    intersection = (actual_mask & expected_mask).sum()
                    union = (actual_mask | expected_mask).sum()
                    self.assertGreater(intersection / union, .98)
                    self.assertAlmostEqual(profile["chest_width_ratio"], 169 / 269, delta=.02)
                    self.assertGreater(profile["row_width_pixels"]["0.5"] / 269,
                                       profile["chest_width_ratio"] + .15)
                    self.assertAlmostEqual(profile["collar_width_ratio"], 64 / 269, delta=.03)
                    self.assertAlmostEqual(profile["collar_depth_ratio"], 10 / 269, delta=.015)
                    self.assertAlmostEqual(profile["sleeve_projected_span_ratio"], 55 / 269, delta=.02)
                    self.assertAlmostEqual(profile["sleeve_cuff_opening_ratio"],
                                           np.hypot(55, 30) / 269, delta=.03)
                    for cuff in profile["sleeve_cuffs"].values():
                        self.assertGreater(cuff["inner_point_fraction"][1], cuff["outer_point_fraction"][1])


if __name__ == "__main__":
    unittest.main()
