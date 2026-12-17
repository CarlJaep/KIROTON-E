"""Photo analysis for the limited adult-male / basic T-shirt fitting prototype."""
import json
import math

import cv2
import numpy as np
from PIL import Image, ImageOps


def read_image(path):
    with Image.open(path) as image:
        return np.array(ImageOps.exif_transpose(image).convert("RGBA"))


def foreground_mask(photo, supplied_mask=None):
    rgb = photo[:, :, :3]
    explicit = supplied_mask is not None or np.any(photo[:, :, 3] < 128)
    if supplied_mask is not None:
        with Image.open(supplied_mask) as image:
            mask = np.array(ImageOps.exif_transpose(image).convert("L"))
        if mask.shape != rgb.shape[:2]:
            raise ValueError("The garment mask must have the same dimensions as the oriented image")
        binary = mask > 127
        method = "provided mask"
    elif explicit:
        binary = photo[:, :, 3] > 127
        method = "image alpha"
    if explicit:
        result = _garment_component(binary, explicit=True)
        if result is None:
            raise ValueError("Garment isolation is unreliable; supply a complete transparent T-shirt photo or --mask")
        mask, box = result
        return mask, box, method

    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
    edge_lab = np.concatenate((lab[0], lab[-1], lab[:, 0], lab[:, -1]))
    edge_saturation = np.concatenate((hsv[0, :, 1], hsv[-1, :, 1], hsv[:, 0, 1], hsv[:, -1, 1]))
    height, width = hsv.shape[:2]
    center = np.s_[height//3:2*height//3, width//3:2*width//3]
    center_saturation, center_value = np.median(hsv[center][..., 1:], axis=(0, 1))
    edge_sat = np.median(edge_saturation)
    border = np.median(edge_lab, axis=0)
    distance = np.linalg.norm(lab - border, axis=2)
    edge_distance = np.linalg.norm(edge_lab - border, axis=1)
    center_contrast = np.median(distance[center])
    edge_noise = float(np.percentile(edge_distance, 95))
    # A uniform backdrop permits lower contrast, while a high contrast
    # product photo still needs a threshold that excludes its drop shadow.
    threshold = max(5, edge_noise + max(2, edge_noise * .2), min(22, center_contrast * .24))
    candidates = []
    if edge_sat > 70 and center_saturation < 65 and edge_sat - center_saturation > 35:
        # Neutral fabric can be either light or dark on a colored surface.
        saturation_limit = min(edge_sat - 20, max(42, center_saturation + 20))
        value_delta = max(48, min(120, center_value * .5))
        neutral = ((hsv[:, :, 1] < saturation_limit) &
                   (np.abs(hsv[:, :, 2].astype(np.float32) - center_value) < value_delta))
        candidates.append((neutral, "neutral fabric on saturated background"))
    candidates.append((distance > threshold, "adaptive background contrast"))
    for candidate, method in candidates:
        result = _garment_component(candidate, explicit=False)
        if result is not None:
            mask, box = result
            return mask, box, method

    raise ValueError("Automatic garment isolation is unreliable; supply a centered cutout or --mask")


def _garment_component(binary, explicit):
    binary = binary.astype(np.uint8) * 255
    if not explicit:
        scale = min(binary.shape) / 1536
        opening = max(3, int(round(5 * scale)) | 1)
        closing = max(3, int(round(13 * scale)) | 1)
        binary = cv2.morphologyEx(binary, cv2.MORPH_OPEN, np.ones((opening, opening), np.uint8))
        binary = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, np.ones((closing, closing), np.uint8))
    contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None
    largest = max(contours, key=cv2.contourArea)
    mask = np.zeros_like(binary)
    cv2.drawContours(mask, [largest], -1, 255, cv2.FILLED)
    if explicit:
        # Alpha and provided masks carry useful internal cutouts.
        mask &= binary
    x, y, width, height = cv2.boundingRect(largest)
    fill = np.count_nonzero(mask) / mask.size
    if not .04 < fill < .94 or min(width, height) < 50:
        return None
    if not explicit and (x == 0 or y == 0 or x + width == mask.shape[1] or y + height == mask.shape[0]):
        return None
    if not explicit and not mask[mask.shape[0]//2, mask.shape[1]//2]:
        return None
    return mask, (x, y, width, height)


def extract_fabric(rgb, mask, box, output):
    x, y, width, height = box
    center_x, center_y = x + width * .50, y + height * .615
    radius = min(width * .24, height * .315)
    for _ in range(12):
        bounds = (round(center_x - radius), round(center_y - radius),
                  round(center_x + radius), round(center_y + radius))
        x0, y0, x1, y1 = bounds
        if radius < 20:
            raise ValueError("No clean central fabric region; use a plain, unobstructed T-shirt image")
        patch_mask = mask[y0:y1, x0:x1]
        if patch_mask.size and np.mean(patch_mask > 0) > .995:
            break
        radius *= .82
    else:
        raise ValueError("Could not extract an unobstructed fabric texture")
    patch = np.array(Image.fromarray(rgb[y0:y1, x0:x1]).resize((512, 512), Image.Resampling.LANCZOS), dtype=np.float32)
    median = np.median(patch, axis=(0, 1))
    # Reduce photographed lighting variation around the observed fabric color.
    # The texture and its preview material use the same photographed color.
    texture = np.rint(np.clip((patch - median) * .48 + median, 0, 255)).astype(np.uint8)
    Image.fromarray(texture).save(output / "fabric.png")
    srgb = median / 255
    linear = np.where(srgb <= .04045, srgb / 12.92, ((srgb + .055) / 1.055) ** 2.4)
    return median.tolist(), linear.tolist()


def _shirt_openings(mask, box, left, right):
    x, y, width, height = box
    torso_slice = slice(round(.70 * height), round(.86 * height))
    torso_left = np.nanmedian(left[torso_slice])
    torso_right = np.nanmedian(right[torso_slice])
    torso_width = torso_right - torso_left + 1
    center = round((torso_left + torso_right) / 2 - x)
    crop = mask[y:y + height, x:x + width] > 0
    top = np.where(crop.any(axis=0), crop.argmax(axis=0), height)
    radius = max(1, round(height * .008))
    top = np.median(np.lib.stride_tricks.sliding_window_view(
        np.pad(top, radius, mode="edge"), 2 * radius + 1), axis=1)
    # A round neckline has low points at both neck/shoulder junctions and a
    # higher image row at its center. Locate the junctions near the torso axis.
    a = max(0, round(center - torso_width * .44))
    b = round(center - torso_width * .08)
    c = round(center + torso_width * .08)
    d = min(width, round(center + torso_width * .44))
    openings = {}
    if a < b < c < d:
        neck_left = a + np.argmin(top[a:b])
        neck_right = c + np.argmin(top[c:d])
        collar_width = (neck_right - neck_left) / height
        collar_depth = (top[center] - (top[neck_left] + top[neck_right]) / 2) / height
        if .10 <= collar_width <= .45 and .008 <= collar_depth <= .20:
            openings["collar_width_ratio"] = float(collar_width)
            openings["collar_depth_ratio"] = float(collar_depth)

    # Find the outer sleeve corners and the lower sleeve/torso junctions.
    # Both are read from the outline, so a downward-angled cuff does not
    # become wider torso fabric or a short horizontal sleeve.
    cuffs = {}
    for side, edge, torso_edge, sign in (("image_left", left, torso_left, -1),
                                          ("image_right", right, torso_right, 1)):
        projection = sign * (edge[:round(.73 * height)] - torso_edge)
        sleeve_rows = np.flatnonzero(projection > max(2, torso_width * .025))
        if not sleeve_rows.size:
            continue
        furthest = np.nanmax(projection)
        near_tip = np.flatnonzero(projection >= furthest - max(1, height * .003))
        outer_y, inner_y = int(near_tip[0]), int(sleeve_rows[-1] + 1)
        outer_x, inner_x = edge[outer_y] - x, edge[inner_y] - x
        if inner_y <= outer_y or not np.isfinite(outer_x + inner_x):
            continue
        opening_width = np.hypot(outer_x - inner_x, outer_y - inner_y) / height
        if .04 <= opening_width <= .55 and furthest / height >= .03:
            cuffs[side] = {
                "outer_point_fraction": [float(outer_x / width), outer_y / height],
                "inner_point_fraction": [float(inner_x / width), inner_y / height],
                "projected_span_ratio": float(furthest / height),
                "opening_width_ratio": float(opening_width),
            }
    if len(cuffs) == 2:
        openings["sleeve_cuffs"] = cuffs
        openings["sleeve_projected_span_ratio"] = float(np.mean([
            cuff["projected_span_ratio"] for cuff in cuffs.values()]))
        openings["sleeve_cuff_opening_ratio"] = float(np.mean([
            cuff["opening_width_ratio"] for cuff in cuffs.values()]))
    return openings


def analyze_shirt(image, mask_path, output, length, length_assumed, reference):
    photo = read_image(image)
    mask, box, method = foreground_mask(photo, mask_path)
    x, y, width, height = box
    row_bounds = []
    for row in mask[y:y + height]:
        columns = np.flatnonzero(row)
        row_bounds.append((columns[0], columns[-1]) if len(columns) else (np.nan, np.nan))
    left, right = np.asarray(row_bounds).T
    row_width = right - left + 1
    widths = {}
    for fraction in (.20, .35, .50, .65, .80, .94):
        width_at_row = row_width[round((height - 1) * fraction)]
        if not np.isfinite(width_at_row) or width_at_row < 2:
            raise ValueError("Garment silhouette has missing sections")
        widths[str(fraction)] = int(width_at_row)

    # Angled sleeves may still cross the midpoint row. Measure the chest
    # immediately below the sleeve cuffs using the lower torso as a guide.
    torso_width = np.nanmedian(row_width[round(.70 * height):round(.86 * height)])
    sleeve_limit = round(.73 * height)
    overhang = np.flatnonzero(row_width[:sleeve_limit] > torso_width * 1.10)
    sleeve_end = int(overhang[-1]) if overhang.size else round(.35 * height)
    chest_fraction = float(np.clip(sleeve_end / height + .035, .42, .76))
    sample_radius = max(2, round(.018 * height))
    chest_row = round(chest_fraction * (height - 1))
    hem_row = round(.94 * (height - 1))
    chest_ratio = float(np.nanmedian(row_width[chest_row - sample_radius:chest_row + sample_radius + 1]) / height)
    hem_ratio = float(np.nanmedian(row_width[hem_row - sample_radius:hem_row + sample_radius + 1]) / height)
    if not .35 <= chest_ratio <= 1.30 or not .35 <= hem_ratio <= 1.50:
        raise ValueError("Silhouette is outside the supported basic T-shirt proportions")
    cutout = photo.copy()
    cutout[:, :, 3] = mask
    Image.fromarray(mask).save(output / "shirt-mask.png")
    Image.fromarray(cutout).save(output / "shirt-cutout.png")
    median, linear = extract_fabric(photo[:, :, :3], mask, box, output)
    return {
        "source_reference": reference,
        "segmentation_method": method,
        "box_pixels": list(box),
        "row_width_pixels": widths,
        "median_srgb": median,
        "texture_preview_linear_rgb": linear,
        "chest_width_ratio": chest_ratio,
        "hem_width_ratio": hem_ratio,
        "span_to_length": width / height,
        "chest_measurement_fraction": chest_fraction,
        "sleeve_lower_fraction": sleeve_end / height,
        **_shirt_openings(mask, box, left, right),
        "shirt_length_m": length,
        "length_assumed": length_assumed,
    }


def analyze_person(image, model, height, height_assumed, reference, *, side_images=(), back_image=None):
    if image is None:
        return {"height_m": height, "height_assumed": height_assumed,
                "source_reference": "standard template", "scope": "Standard adult male template"}
    import mediapipe as mp

    photo = mp.Image(image_format=mp.ImageFormat.SRGB,
                     data=np.ascontiguousarray(read_image(image)[:, :, :3]))
    options = mp.tasks.vision.PoseLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(model)), num_poses=1)
    with mp.tasks.vision.PoseLandmarker.create_from_options(options) as detector:
        result = detector.detect(photo)
    if not result.pose_landmarks or not result.pose_world_landmarks:
        raise ValueError("No person detected in the reference photo")
    names = {11: "left_shoulder", 12: "right_shoulder", 23: "left_hip", 24: "right_hip"}
    points, world = result.pose_landmarks[0], result.pose_world_landmarks[0]
    landmarks = {name: {"x": points[i].x, "y": points[i].y, "visibility": points[i].visibility}
                 for i, name in names.items()}
    if any(point["visibility"] < .60 for point in landmarks.values()):
        raise ValueError("Insufficient shoulder/hip visibility; take a front-facing photo")
    xyz = lambda point: np.array([point.x, point.y, point.z])
    left_shoulder, right_shoulder, left_hip, right_hip = (xyz(world[i]) for i in names)
    shoulder = math.dist(left_shoulder, right_shoulder)
    hip = math.dist(left_hip, right_hip)
    torso = math.dist((left_shoulder + right_shoulder) / 2, (left_hip + right_hip) / 2)
    if torso < .05 or not math.isfinite(shoulder + hip + torso):
        raise ValueError("Invalid body proportions")
    profile = {
        "source_reference": reference,
        "landmarks": landmarks,
        "upper_body_ratios": {"shoulder_to_torso": shoulder / torso, "hip_to_torso": hip / torso},
        "height_m": height, "height_assumed": height_assumed,
        "scope": "Shoulder and hip proportions only; the head, depth and lower body retain the template.",
    }
    from body_shape import analyze_body_silhouette

    silhouette = analyze_body_silhouette(image, model, height, side_images=side_images, back_image=back_image)
    profile.update(silhouette)
    if len(profile.get("silhouette_sections", {})) < 2:
        raise ValueError("Full-body silhouette could not be measured; use a clear standing full-body photo")
    profile["scope"] = "Photo-informed torso, joint and limb proportions; covered body and facial details are approximate."
    return profile


def write_profile(output, filename, profile):
    (output / filename).write_text(json.dumps(profile, indent=2), encoding="utf-8")
