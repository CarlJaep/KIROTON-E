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
    else:
        hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
        lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
        edge_lab = np.concatenate((lab[0], lab[-1], lab[:, 0], lab[:, -1]))
        edge_saturation = np.concatenate((hsv[0, :, 1], hsv[-1, :, 1], hsv[:, 0, 1], hsv[:, -1, 1]))
        height, width = hsv.shape[:2]
        center_saturation = np.median(hsv[height//3:2*height//3, width//3:2*width//3, 1])
        if np.median(edge_saturation) > 70 and center_saturation < 30:
            # Validated on the reference white shirt lying on a brown carpet.
            binary = (hsv[:, :, 1] < 42) & (hsv[:, :, 2] > 100)
            method = "pale foreground on saturated background"
        else:
            border = np.median(edge_lab, axis=0)
            distance = np.linalg.norm(lab - border, axis=2)
            edge_distance = np.linalg.norm(edge_lab - border, axis=1)
            threshold = max(22, float(np.percentile(edge_distance, 95)) + 9)
            binary = distance > threshold
            method = "contrasting uniform background"
    binary = binary.astype(np.uint8) * 255
    if not explicit:
        scale = min(binary.shape) / 1536
        opening = max(3, int(round(5 * scale)) | 1)
        closing = max(3, int(round(13 * scale)) | 1)
        binary = cv2.morphologyEx(binary, cv2.MORPH_OPEN, np.ones((opening, opening), np.uint8))
        binary = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, np.ones((closing, closing), np.uint8))
    contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        raise ValueError("No garment was isolated; supply a transparent photo or --mask")
    largest = max(contours, key=cv2.contourArea)
    mask = np.zeros_like(binary)
    cv2.drawContours(mask, [largest], -1, 255, cv2.FILLED)
    x, y, width, height = cv2.boundingRect(largest)
    fill = np.count_nonzero(mask) / mask.size
    if not .04 < fill < .94 or min(width, height) < 50:
        raise ValueError("Garment isolation is unreliable; supply a transparent photo or --mask")
    if not explicit and (x == 0 or y == 0 or x + width == mask.shape[1] or y + height == mask.shape[0]):
        raise ValueError("Automatic mask touches the image border; provide a centered cutout or --mask")
    return mask, (x, y, width, height), method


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
    # Reduce photographed lighting variation; neutral pale cloth gets a white
    # reference level. Other cloth retains its photographed median color.
    target_color = np.full(3, 222.0) if median.min() > 145 and np.ptp(median) < 28 else median
    texture = np.clip((patch - median) * .48 + target_color, 0, 255).astype(np.uint8)
    Image.fromarray(texture).save(output / "fabric.png")
    srgb = target_color / 255
    linear = np.where(srgb <= .04045, srgb / 12.92, ((srgb + .055) / 1.055) ** 2.4)
    return median.tolist(), linear.tolist()


def analyze_shirt(image, mask_path, output, length, length_assumed, reference):
    photo = read_image(image)
    mask, box, method = foreground_mask(photo, mask_path)
    x, y, width, height = box
    widths = {}
    for fraction in (.20, .35, .50, .65, .80, .94):
        columns = np.flatnonzero(mask[y + round((height - 1) * fraction)])
        if len(columns) < 2:
            raise ValueError("Garment silhouette has missing sections")
        widths[str(fraction)] = int(columns[-1] - columns[0] + 1)
    chest_ratio = widths["0.5"] / height
    hem_ratio = widths["0.94"] / height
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
        "shirt_length_m": length,
        "length_assumed": length_assumed,
    }


def analyze_person(image, model, height, height_assumed, reference):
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
    return {
        "source_reference": reference,
        "landmarks": landmarks,
        "upper_body_ratios": {"shoulder_to_torso": shoulder / torso, "hip_to_torso": hip / torso},
        "height_m": height, "height_assumed": height_assumed,
        "scope": "Shoulder and hip proportions only; the head, depth and lower body retain the template.",
    }


def write_profile(output, filename, profile):
    (output / filename).write_text(json.dumps(profile, indent=2), encoding="utf-8")
