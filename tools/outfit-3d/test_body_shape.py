import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from PIL import Image

from body_shape import _measure_view


class BodyShapeTests(unittest.TestCase):
    def _measure(self, body_width, side=False, cropped=False):
        height, width = 600, 400
        mask = np.zeros((height, width), dtype=np.float32)
        half = body_width // 2
        mask[40:140, 180:220] = 1
        mask[125:326, 200-half:200+half] = 1
        if not side:
            mask[140:161, 45:355] = 1
            mask[325:560, 150:198] = 1
            mask[325:560, 202:250] = 1
        else:
            mask[325:560, 180:220] = 1
        # Another person perhaps appears in the scene, away from the subject.
        mask[250:350, 330:365] = 1
        if cropped:
            mask[0:40, 180:220] = 1

        positions = np.zeros((33, 2))
        positions[:] = (200, 90)
        positions[11], positions[12] = ((190, 140), (210, 140)) if side else ((150, 140), (250, 140))
        positions[13], positions[14] = (100, 150), (300, 150)
        positions[15], positions[16] = (50, 150), (350, 150)
        positions[23], positions[24] = (175, 300), (225, 300)
        positions[25], positions[26] = (170, 430), (230, 430)
        positions[27], positions[28] = (170, 530), (230, 530)
        positions[29:33] = [(170, 550), (230, 550), (170, 557), (230, 557)]
        landmarks = [SimpleNamespace(x=x/width, y=y/height, visibility=1.)
                     for x, y in positions]
        result = SimpleNamespace(pose_landmarks=[landmarks],
                                 segmentation_masks=[SimpleNamespace(numpy_view=lambda: mask)])
        detector = SimpleNamespace(detect=lambda _: result)
        media = SimpleNamespace(Image=lambda **kwargs: None,
                                ImageFormat=SimpleNamespace(SRGB=1))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input.png"
            Image.new("RGB", (width, height), "gray").save(path)
            return _measure_view(path, detector, media, side)

    def test_torso_width_changes_with_silhouette_despite_equal_landmarks(self):
        narrower, error = self._measure(100)
        self.assertIsNone(error)
        broader, error = self._measure(152)
        self.assertIsNone(error)
        for section in ("chest", "waist", "abdomen", "hip"):
            narrow = narrower["sections"][section]["diameter_ratio"]
            broad = broader["sections"][section]["diameter_ratio"]
            self.assertAlmostEqual(narrow, 100/520, delta=.015)
            self.assertAlmostEqual(broad, 152/520, delta=.015)
            self.assertGreater(broad - narrow, .08)

    def test_side_projection_measures_depth(self):
        side, error = self._measure(112, side=True)
        self.assertIsNone(error)
        self.assertAlmostEqual(side["sections"]["chest"]["diameter_ratio"],
                               112/520, delta=.015)

    def test_joint_ratios_follow_photographed_proportions(self):
        measured, error = self._measure(152)
        self.assertIsNone(error)
        joints = measured["joints"]
        self.assertAlmostEqual(joints["hip_height_fraction"], 259 / 520, delta=.01)
        self.assertAlmostEqual(joints["knee_height_fraction"], 129 / 520, delta=.01)
        self.assertAlmostEqual(joints["shoulder_span_fraction"], 100 / 520, delta=.01)
        self.assertAlmostEqual(joints["ankle_span_fraction"], 60 / 520, delta=.01)

    def test_cropped_subject_does_not_supply_standing_proportions(self):
        measured, error = self._measure(152, cropped=True)
        self.assertIsNone(measured)
        self.assertIn("full-body photo", error)


if __name__ == "__main__":
    unittest.main()
