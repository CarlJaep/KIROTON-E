"""Estimate visible body proportions from pose landmarks and person masks."""

import cv2
import numpy as np
from PIL import Image, ImageOps


# Positions relative to the shoulder/hip midpoint line. The first section is
# below the upper arms in a relaxed T/A pose; the last is over the hip joint.
SECTION_POSITIONS = {
    "chest": .40,
    "ribcage": .50,
    "waist": .60,
    "abdomen": .75,
    "lower_abdomen": .90,
    "hip": 1.05,
}


def _median(values):
    return float(np.median(values)) if values else None


def _subject_mask(probabilities, torso_center):
    mask = np.asarray(probabilities).squeeze() > .55
    mask = cv2.morphologyEx(mask.astype(np.uint8), cv2.MORPH_CLOSE,
                            np.ones((3, 3), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
    if count < 2:
        return None

    height, width = mask.shape
    x, y = np.rint(torso_center).astype(int)
    if not (0 <= x < width and 0 <= y < height):
        return None
    label = labels[y, x]
    if not label:
        radius = max(3, round(min(width, height) * .02))
        neighborhood = labels[max(0, y-radius):y+radius+1,
                              max(0, x-radius):x+radius+1]
        candidates = neighborhood[neighborhood > 0]
        if not candidates.size:
            return None
        label = np.bincount(candidates).argmax()
    if stats[label, cv2.CC_STAT_AREA] < mask.size * .025:
        return None
    return labels == label


def _row_span(mask, y, center_x):
    if not 0 <= y < mask.shape[0]:
        return None
    row = mask[y].astype(np.int8)
    edges = np.flatnonzero(np.diff(np.pad(row, (1, 1))))
    for left, right in zip(edges[::2], edges[1::2]):
        if left <= center_x < right:
            return float(left), float(right)
    return None


def _arm_clip(span, y, center_x, points, standing_height):
    """Trim projected arm thickness when the arm joins a torso row."""
    left, right = span
    for shoulder, elbow, wrist in ((11, 13, 15), (12, 14, 16)):
        for a, b in ((shoulder, elbow), (elbow, wrist)):
            start, end = points[a], points[b]
            delta = end[:2] - start[:2]
            if min(start[2], end[2]) < .65 or abs(delta[1]) < standing_height * .05:
                continue
            fraction = (y - start[1]) / delta[1]
            if not 0 <= fraction <= 1:
                continue
            arm_x = start[0] + fraction * delta[0]
            # The mask can join a bent or lowered arm to the torso. Only trim
            # when the arm center is distinct from the torso center.
            if not left < arm_x < right:
                continue
            if arm_x < center_x - .085 * standing_height:
                left = max(left, arm_x + .028 * standing_height)
            if arm_x > center_x + .085 * standing_height:
                right = min(right, arm_x - .028 * standing_height)
    return left, right


def _limb_width(mask, points, a, b, standing_height, section, bounds):
    start, end = points[a], points[b]
    if min(start[2], end[2]) < .70:
        return None
    direction = end[:2] - start[:2]
    length = np.linalg.norm(direction)
    if length < standing_height * .08:
        return None
    normal = np.array([-direction[1], direction[0]]) / length
    offsets = np.arange(-round(standing_height * .13),
                        round(standing_height * .13) + 1)
    middle = len(offsets) // 2
    widths = []
    for fraction in (section-.05, section, section+.05):
        center = start[:2] + direction * fraction
        locations = np.rint(center + offsets[:, None] * normal).astype(int)
        x, y = locations.T
        valid = ((x >= 0) & (x < mask.shape[1]) &
                 (y >= 0) & (y < mask.shape[0]))
        samples = np.zeros_like(valid)
        samples[valid] = mask[y[valid], x[valid]]
        if not samples[middle]:
            continue
        edges = np.flatnonzero(np.diff(np.pad(samples.astype(np.int8), (1, 1))))
        for left, right in zip(edges[::2], edges[1::2]):
            if left <= middle < right and left > 0 and right < len(samples):
                width = (right - left) / standing_height
                if bounds[0] <= width <= bounds[1]:
                    widths.append(float(width))
    return _median(widths) if len(widths) >= 2 else None


def _joined_leg_width(mask, points, standing_height, start_pair, end_pair, position, bounds):
    """Estimate mean leg diameter when the two legs touch in projection."""
    if points[[*start_pair, *end_pair], 2].min() < .65:
        return None
    starts, ends = points[list(start_pair), :2], points[list(end_pair), :2]
    widths = []
    for fraction in (position - .05, position, position + .05):
        legs = starts + (ends - starts) * fraction
        separation = abs(legs[0, 0] - legs[1, 0])
        if (separation < standing_height * .05
                or abs(legs[0, 1] - legs[1, 1]) > standing_height * .04):
            continue
        mid = legs.mean(axis=0)
        span = _row_span(mask, round(mid[1]), mid[0])
        if span is None or min(legs[:, 0]) < span[0] or max(legs[:, 0]) >= span[1]:
            continue
        combined = span[1] - span[0]
        ratio = combined / (2 * standing_height)
        if 1.25 <= combined / separation <= 2.8 and bounds[0] <= ratio <= bounds[1]:
            widths.append(ratio)
    return _median(widths) if len(widths) >= 2 else None


def _head_dimensions(mask, top, shoulder, standing_height, side):
    """Measure coarse head and neck geometry above the shoulder line."""
    head_and_neck = shoulder[1] - top
    if not .12 <= head_and_neck / standing_height <= .28:
        return {}

    def widths_between(start, end):
        sizes = []
        for y in range(round(top + start * head_and_neck),
                       round(top + end * head_and_neck) + 1):
            columns = np.flatnonzero(mask[y])
            if len(columns) < 2:
                continue
            size = columns[-1] - columns[0] + 1
            center = (columns[0] + columns[-1]) / 2
            # Reject rows containing disconnected shapes or an unrelated region.
            if len(columns) / size < .85 or abs(center - shoulder[0]) > standing_height * .16:
                continue
            ratio = size / standing_height
            if .045 <= ratio <= .22:
                sizes.append(float(ratio))
        return sizes

    head_sizes = widths_between(.27, .52)
    dimension = "head_depth_fraction" if side else "head_width_fraction"
    result = {}
    if len(head_sizes) >= 5:
        result[dimension] = _median(head_sizes)
    if side or dimension not in result:
        return result

    # On the front/back, just above the collar the neck is narrower than
    # the head and shoulders. A low percentile suppresses the jaw flare.
    neck_sizes = widths_between(.57, .74)
    if len(neck_sizes) >= 5:
        neck = float(np.percentile(neck_sizes, 25))
        if .5 * result[dimension] <= neck <= result[dimension] * 1.05:
            result["neck_width_fraction"] = neck
    return result


def _joint_proportions(points, floor, standing_height, side):
    proportions = {}
    joints = {"shoulder": (11, 12), "hip": (23, 24),
              "knee": (25, 26), "ankle": (27, 28)}
    for name, pair in joints.items():
        landmarks = points[list(pair)]
        if landmarks[:, 2].min() < .60:
            continue
        level = (floor - landmarks[:, 1].mean()) / standing_height
        if 0 < level < 1:
            proportions[f"{name}_height_fraction"] = float(level)
        if not side:
            separation = abs(landmarks[0, 0] - landmarks[1, 0]) / standing_height
            proportions[f"{name}_span_fraction"] = float(separation)
    return proportions


def _side_center_reference(mask, points, hip, standing_height):
    nose = points[0]
    ears = points[[7, 8]]
    visible = ears[ears[:, 2] > .50]
    if not len(visible) or nose[2] < .55:
        return None
    direction = nose[0] - visible[:, 0].mean()
    if abs(direction) < standing_height * .012:
        return None
    span = _row_span(mask, round(hip[1]), hip[0])
    if span is None:
        return None
    return np.sign(direction), (span[0] + span[1]) / 2


def _side_leg_width(mask, points, a, b, standing_height, position):
    if points[[*a, *b], 2].min() < .55:
        return None
    center = points[list(a), :2].mean(axis=0) * (1 - position) + points[list(b), :2].mean(axis=0) * position
    values = []
    for row in range(round(center[1] - standing_height * .008), round(center[1] + standing_height * .008) + 1):
        span = _row_span(mask, row, center[0])
        if span:
            ratio = (span[1] - span[0]) / standing_height
            if .025 <= ratio <= .20:
                values.append(ratio)
    return _median(values) if len(values) >= 3 else None


def _measure_view(path, detector, mp, side):
    with Image.open(path) as source:
        image = ImageOps.exif_transpose(source).convert("RGB")
        image.thumbnail((1200, 1200), Image.Resampling.LANCZOS)
        photo = np.array(image)
    height, width = photo.shape[:2]
    result = detector.detect(mp.Image(image_format=mp.ImageFormat.SRGB,
                                      data=np.ascontiguousarray(photo)))
    if not result.pose_landmarks or not result.segmentation_masks:
        return None, "Person landmarks or segmentation unavailable"

    points = np.array([[p.x * width, p.y * height, p.visibility]
                       for p in result.pose_landmarks[0]])
    shoulder = points[[11, 12], :2].mean(axis=0)
    hip = points[[23, 24], :2].mean(axis=0)
    if points[[11, 12, 23, 24], 2].min() < .55:
        return None, "Insufficient shoulder/hip landmark visibility"
    mask = _subject_mask(result.segmentation_masks[0].numpy_view(),
                         (shoulder + hip) / 2)
    if mask is None:
        return None, "Person segmentation is incomplete"

    top, floor = np.flatnonzero(mask.any(axis=1))[[0, -1]]
    standing_height = float(floor - top + 1)
    torso_height = hip[1] - shoulder[1]
    foot_y = max(points[i, 1] for i in (27, 28, 29, 30, 31, 32)
                 if points[i, 2] >= .40) if np.any(points[27:33, 2] >= .40) else 0
    if (top <= 1 or floor >= height-2 or standing_height < height * .35
            or not .18 <= torso_height / standing_height <= .42
            or (shoulder[1] - top) / standing_height < .12
            or foot_y < floor - standing_height * .15):
        return None, "Use an upright full-body photo with the head and feet visible"

    shoulder_span = abs(points[11, 0] - points[12, 0]) / standing_height
    if side and shoulder_span > .15:
        return None, "Side photo is too oblique for a reliable depth projection"
    if not side and shoulder_span < .10:
        return None, "Front/back photo is too oblique for a reliable width projection"

    sections = {}
    side_reference = _side_center_reference(mask, points, hip, standing_height) if side else None
    half_band = max(2, round(torso_height * .025))
    maximum_width = .36 if side else max(.37, shoulder_span * 1.65)
    for name, position in SECTION_POSITIONS.items():
        center = shoulder + (hip - shoulder) * position
        widths, center_offsets = [], []
        for y in range(round(center[1]) - half_band, round(center[1]) + half_band + 1):
            span = _row_span(mask, y, center[0])
            if span is None:
                continue
            if not side:
                span = _arm_clip(span, y, center[0], points, standing_height)
            ratio = (span[1] - span[0]) / standing_height
            if .08 <= ratio <= maximum_width:
                widths.append(ratio)
                if side_reference is not None:
                    sign, hip_center = side_reference
                    center_offsets.append(sign * ((span[0] + span[1]) / 2 - hip_center) / standing_height)
        if len(widths) >= half_band + 1:
            sections[name] = {
                "height_ratio": float((floor - center[1]) / standing_height),
                "diameter_ratio": _median(widths),
            }
            if center_offsets:
                sections[name]["sagittal_center_offset"] = _median(center_offsets)

    limbs = {}
    if not side:
        for name, pairs, fraction, bounds in (
            ("upper_arm_width_fraction", ((11, 13), (12, 14)), .60, (.025, .13)),
            ("forearm_width_fraction", ((13, 15), (14, 16)), .45, (.018, .10)),
            ("thigh_width_fraction", ((23, 25), (24, 26)), .48, (.045, .17)),
            ("knee_width_fraction", ((25, 27), (26, 28)), .10, (.022, .13)),
            ("calf_width_fraction", ((25, 27), (26, 28)), .45, (.022, .12)),
            ("ankle_width_fraction", ((25, 27), (26, 28)), .82, (.018, .10)),
        ):
            if name in ("thigh_width_fraction", "knee_width_fraction", "calf_width_fraction", "ankle_width_fraction"):
                joined = _joined_leg_width(mask, points, standing_height,
                                           (pairs[0][0], pairs[1][0]), (pairs[0][1], pairs[1][1]), fraction, bounds)
                if joined is not None:
                    limbs[name] = joined
                    continue
            samples = [_limb_width(mask, points, a, b, standing_height, fraction, bounds)
                       for a, b in pairs]
            values = [value for value in samples if value is not None]
            if values:
                limbs[name] = _median(values)
    else:
        for name, a, b, position in (
            ("thigh_depth_fraction", (23, 24), (25, 26), .42),
            ("knee_depth_fraction", (25, 26), (27, 28), .10),
            ("calf_depth_fraction", (25, 26), (27, 28), .45),
        ):
            value = _side_leg_width(mask, points, a, b, standing_height, position)
            if value is not None:
                limbs[name] = value

    if not sections:
        return None, "No unoccluded torso sections could be measured"
    return {
        "sections": sections,
        "limbs": limbs,
        "head": _head_dimensions(mask, top, shoulder, standing_height, side),
        "joints": _joint_proportions(points, floor, standing_height, side),
    }, None


def analyze_body_silhouette(front_image, model, height, *, side_images=(), back_image=None):
    """Return width/depth ratios measured over the clothed silhouette.

    The supplied height is in meters. Section diameters and levels are fractions
    of that height. No depth value is fabricated from a single frontal image.
    """
    import mediapipe as mp

    if front_image is None:
        return {}
    options = mp.tasks.vision.PoseLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(model)),
        num_poses=1, output_segmentation_masks=True)
    frontal_views, side_views, warnings = [], [], []
    inputs = [("front", front_image, False)]
    if back_image is not None:
        inputs.append(("back", back_image, False))
    inputs.extend((f"side {index}", path, True)
                  for index, path in enumerate(side_images or (), start=1))
    with mp.tasks.vision.PoseLandmarker.create_from_options(options) as detector:
        for label, path, is_side in inputs:
            measurements, error = _measure_view(path, detector, mp, is_side)
            if error:
                warnings.append(f"{label}: {error}")
                continue
            (side_views if is_side else frontal_views).append(measurements)

    sections, evidence = {}, {}
    for name, position in SECTION_POSITIONS.items():
        frontal = [view["sections"][name] for view in frontal_views
                   if name in view["sections"]]
        side = [view["sections"][name] for view in side_views
                if name in view["sections"]]
        if not frontal:
            continue
        widths = [view["diameter_ratio"] for view in frontal]
        depths = [view["diameter_ratio"] for view in side]
        sections[name] = {
            "height_ratio": _median([view["height_ratio"] for view in frontal]),
            "width_ratio": _median(widths),
            "depth_ratio": _median(depths),
            "torso_position": position,
        }
        offsets = [view["sagittal_center_offset"] for view in side if "sagittal_center_offset" in view]
        if offsets:
            sections[name]["sagittal_center_offset"] = _median(offsets)
        evidence[name] = {
            "width_views": len(widths),
            "depth_views": len(depths),
            "width_spread": max(widths) - min(widths) if len(widths) > 1 else None,
            "depth_spread": max(depths) - min(depths) if len(depths) > 1 else None,
        }

    limbs = {}
    all_views = frontal_views + side_views
    limb_names = {name for view in all_views for name in view["limbs"]}
    for name in sorted(limb_names):
        values = [view["limbs"][name] for view in all_views if name in view["limbs"]]
        if values:
            limbs[name] = _median(values)

    head = {}
    for name in ("head_width_fraction", "head_depth_fraction", "neck_width_fraction"):
        samples = [view["head"][name] for view in frontal_views + side_views
                   if name in view["head"]]
        if samples:
            head[name] = _median(samples)

    joints = {}
    for name in sorted({key for view in all_views for key in view["joints"]}):
        # Frontal views give the most stable vertical landmark locations;
        # side views are available as a fallback for occluded joints.
        samples = [view["joints"][name] for view in frontal_views if name in view["joints"]]
        if not samples:
            samples = [view["joints"][name] for view in side_views if name in view["joints"]]
        joints[name] = _median(samples)

    return {
        "silhouette_sections": sections,
        "silhouette_limb_ratios": limbs,
        "silhouette_head_ratios": head,
        "silhouette_joint_ratios": joints,
        "silhouette_confidence": {
            "method": "Pose landmarks plus connected person silhouette",
            "standing_height_m": float(height),
            "front_view_count": len(frontal_views),
            "side_view_count": len(side_views),
            "front_only": bool(frontal_views and not side_views),
            "section_evidence": evidence,
            "warnings": warnings,
            "scope": "Projected clothed silhouette; fabric thickness, pose and perspective affect measurement",
        },
    }
