"""Build separately replaceable GLB garments on a CC0 MakeHuman base.

Run with Blender's Python using the generate.py entry point. The image and
optional body profiles are prepared by the host Python process.
"""
import argparse
import json
import math
import sys
from collections import Counter, defaultdict, deque
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

def read_obj(path):
    vertices, texcoords, faces, uvfaces, groups = [], [], [], [], []
    group = ""
    for line in path.read_text(encoding="utf-8").splitlines():
        fields = line.split()
        if not fields:
            continue
        if fields[0] == "v":
            vertices.append([float(v) for v in fields[1:4]])
        elif fields[0] == "vt":
            texcoords.append([float(v) for v in fields[1:3]])
        elif fields[0] == "g":
            group = fields[1]
        elif fields[0] == "f":
            tokens = [v.split("/") for v in fields[1:]]
            faces.append([int(v[0]) - 1 for v in tokens])
            uvfaces.append([int(v[1]) - 1 if len(v) > 1 and v[1] else -1 for v in tokens])
            groups.append(group)
    return np.array(vertices), texcoords, faces, uvfaces, groups

def joint_center(vertices, faces, groups, name):
    ids = sorted({i for face, group in zip(faces, groups) if group == name for i in face})
    return vertices[ids].mean(axis=0)

def adult_male_template(vertices, assets):
    # A neutral average of the three supplied CC0 male-adult target meshes.
    displacement = np.zeros_like(vertices)
    for target in ("african-male-young", "asian-male-young", "caucasian-male-young"):
        for line in (assets / (target + ".target")).read_text().splitlines():
            fields = line.split()
            if len(fields) == 4 and fields[0].isdigit():
                displacement[int(fields[0])] += np.array([float(v) for v in fields[1:]]) / 3
    return vertices + displacement

def torso_section(vertices, edges, y, shoulder_x):
    """Intersect the skin surface at an anatomical height, excluding the arms."""
    starts, ends = vertices[edges[:, 0]], vertices[edges[:, 1]]
    crossing = (starts[:, 1] < y) != (ends[:, 1] < y)
    starts, ends = starts[crossing], ends[crossing]
    points = starts + (ends - starts) * ((y - starts[:, 1]) / (ends[:, 1] - starts[:, 1]))[:, None]
    points = points[np.abs(points[:, 0]) < shoulder_x * 1.20]
    if len(points) < 8:
        raise ValueError("Could not intersect the template torso")
    return float(np.ptp(points[:, 0])), float(np.ptp(points[:, 2])), float((points[:, 2].min() + points[:, 2].max()) / 2)


def leg_section(vertices, edges, y):
    starts, ends = vertices[edges[:, 0]], vertices[edges[:, 1]]
    crossing = (starts[:, 1] < y) != (ends[:, 1] < y)
    a, b = starts[crossing], ends[crossing]
    points = a + (b - a) * ((y - a[:, 1]) / (b[:, 1] - a[:, 1]))[:, None]
    points = points[points[:, 0] > 0]
    if len(points) < 8:
        return None
    return (float(np.ptp(points[:, 0])), float(np.ptp(points[:, 2])),
            float((points[:, 0].min() + points[:, 0].max()) / 2),
            float((points[:, 2].min() + points[:, 2].max()) / 2))


def personalize_legs(changed, vertices, faces, groups, edges, profile, hip, knee, floor, stature):
    joints = profile.get("silhouette_joint_ratios", {})
    limbs = profile.get("silhouette_limb_ratios", {})
    if not joints or not ("thigh_width_fraction" in limbs or "calf_width_fraction" in limbs):
        return
    ankle = joint_center(vertices, faces, groups, "joint-l-ankle")
    y = vertices[:, 1]
    joint_levels = [ankle[1], knee[1], hip[1]]
    centerline_x = np.array([ankle[0], knee[0], hip[0]])
    # Keep the legs independent. Observed spacing is respected up to the
    # minimum required for two surfaces to retain a small clearance.
    observed_centers = centerline_x.copy()
    for index, name in enumerate(("ankle", "knee", "hip")):
        span = joints.get(f"{name}_span_fraction")
        if span is not None and .035 <= span <= .25:
            observed_centers[index] = span * stature / 2
    if "ankle_span_fraction" not in joints and "knee_span_fraction" in joints:
        observed_centers[0] = observed_centers[1] + .4 * (centerline_x[0] - centerline_x[1])

    sections = [
        (ankle[1], "ankle"),
        (knee[1] + .45 * (ankle[1] - knee[1]), "calf"),
        (knee[1], "knee"),
        (hip[1] + .48 * (knee[1] - hip[1]), "thigh"),
    ]
    anchors = []
    for level, name in sections:
        section = leg_section(vertices, edges, level)
        if section is None:
            continue
        width, depth, base_center, z_center = section
        observed_width = limbs.get(f"{name}_width_fraction")
        observed_depth = limbs.get(f"{name}_depth_fraction")
        width_scale = np.clip(observed_width * stature * .89 / max(width, .01), .78, 1.48) if observed_width else 1.
        depth_scale = np.clip(observed_depth * stature * .83 / max(depth, .01), .78, 1.42) if observed_depth else 1 + .65 * (width_scale - 1)
        desired_center = np.interp(level, joint_levels, observed_centers)
        desired_center = max(desired_center, width * width_scale / 2 + .05)
        anchors.append((level, width_scale, depth_scale, base_center, desired_center, z_center))
    if len(anchors) < 2:
        return
    anchors.sort()
    first, last = anchors[0], anchors[-1]
    anchors = [(floor, 1., 1., first[3], first[4], first[5]), *anchors,
               (hip[1], 1., 1., hip[0], observed_centers[-1], hip[2])]
    levels, wx, wz, source_x, target_x, center_z = np.array(anchors).T
    sign = np.sign(vertices[:, 0])
    xs = np.interp(y, levels, source_x)
    xt = np.interp(y, levels, target_x)
    zc = np.interp(y, levels, center_z)
    leg_x = sign * (xt + (np.abs(vertices[:, 0]) - xs) * np.interp(y, levels, wx))
    leg_z = zc + (vertices[:, 2] - zc) * np.interp(y, levels, wz)
    blend = np.clip((hip[1] - .40 - y) / 1.55, 0., 1.)
    changed[:, 0] = changed[:, 0] * (1 - blend) + leg_x * blend
    changed[:, 2] = changed[:, 2] * (1 - blend) + leg_z * blend


def personalize_height(changed, vertices, faces, groups, profile, floor, top, hip, knee, shoulder):
    joints = profile.get("silhouette_joint_ratios", {})
    if not joints:
        return
    ankle = joint_center(vertices, faces, groups, "joint-l-ankle")
    stature = top - floor
    levels = [floor, ankle[1], knee[1], hip[1], shoulder[1], top]
    target = [floor]
    for name, level, maximum_shift in zip(("ankle", "knee", "hip", "shoulder"), levels[1:-1], (.035, .065, .080, .055)):
        observed = joints.get(f"{name}_height_fraction", (level - floor) / stature)
        desired = floor + observed * stature
        target.append(float(np.clip(desired, level - maximum_shift * stature, level + maximum_shift * stature)))
    target.append(top)
    if np.all(np.diff(target) > stature * .035):
        changed[:, 1] = np.interp(vertices[:, 1], levels, target)


def deform_silhouette(vertices, faces, groups, profile, shoulder, hip, shoulder_factor):
    sections = profile["silhouette_sections"]
    body_faces = [face for face, group in zip(faces, groups) if group == "body"]
    used = sorted({index for face in body_faces for index in face})
    edges = np.array(sorted({tuple(sorted((a, b))) for face in body_faces
                             for a, b in zip(face, face[1:] + face[:1])}))
    floor, top = vertices[used, 1].min(), vertices[used, 1].max()
    stature = top - floor
    torso_height = shoulder[1] - hip[1]
    anchors = []
    center_shifts = []
    measurements = {}
    hip_section = sections.get("hip", {})
    hip_level = shoulder[1] - hip_section.get("torso_position", 1.05) * torso_height
    _, _, hip_center = torso_section(vertices, edges, hip_level, shoulder[0])
    for name, section in sections.items():
        if not .25 <= section.get("torso_position", -1) <= 1.15:
            continue
        observed_width = section.get("width_ratio")
        if observed_width is None or not .10 <= observed_width <= .43:
            continue
        level = shoulder[1] - section["torso_position"] * torso_height
        base_width, base_depth, base_center = torso_section(vertices, edges, level, shoulder[0])
        # The photographs include clothing, so allow modest ease when
        # estimating the underlying body from the visible silhouette.
        target_width = observed_width * stature * .94
        width = float(np.clip(target_width / base_width, .78, 1.85))
        observed_depth = section.get("depth_ratio")
        if observed_depth is not None and .08 <= observed_depth <= .40:
            depth = float(np.clip(observed_depth * stature * .94 / base_depth, .78, 1.95))
        else:
            depth = 1 + .72 * (width - 1)
        anchors.append((float(level), width, depth))
        side_offset = section.get("sagittal_center_offset")
        if side_offset is not None:
            desired_center = hip_center + (side_offset - hip_section.get("sagittal_center_offset", 0.)) * stature
            scaled_center = .12 + (base_center - .12) * depth
            center_shifts.append((level, float(np.clip(desired_center - scaled_center, -.075 * stature, .075 * stature))))
        measurements[name] = {
            "template_width_m": base_width / stature * profile["height_m"],
            "template_depth_m": base_depth / stature * profile["height_m"],
            "estimated_width_m": base_width * width / stature * profile["height_m"],
            "estimated_depth_m": base_depth * depth / stature * profile["height_m"],
            "depth_from_side_photo": observed_depth is not None,
        }
    if len(anchors) < 2:
        return None
    anchors.sort()
    lower, upper = anchors[0], anchors[-1]
    mid_width = max(anchor[1] for anchor in anchors)
    mid_depth = max(anchor[2] for anchor in anchors)
    shoulder_span = profile.get("silhouette_joint_ratios", {}).get("shoulder_span_fraction")
    if shoulder_span is not None and .15 <= shoulder_span <= .37:
        shoulder_width = max(float(np.clip(shoulder_span * stature / (2 * shoulder[0]), .85, 1.50)),
                             1 + .12 * (upper[1] - 1))
    else:
        shoulder_width = max(shoulder_factor, 1 + .65 * (upper[1] - 1))
    neck_y = shoulder[1] + .95
    thigh_level = lower[0] - 2.0
    thigh_width = 1 + .30 * (mid_width - 1)
    thigh_ratio = profile.get("silhouette_limb_ratios", {}).get("thigh_width_fraction")
    if thigh_ratio is not None:
        skin = vertices[used]
        band = skin[(np.abs(skin[:, 1] - thigh_level) < .25) & (skin[:, 0] > 0)]
        if len(band) > 6:
            thigh_width = float(np.clip(thigh_ratio * stature * .90 / max(np.ptp(band[:, 0]), .01), .85, 1.35))
    anchors.extend([
        (floor, 1., 1.),
        (-4.0, 1., 1.),
        (thigh_level, thigh_width, 1 + .30 * (mid_depth - 1)),
        (shoulder[1], shoulder_width, 1 + .55 * (upper[2] - 1)),
        (neck_y, 1., 1.),
        (top, 1., 1.),
    ])
    anchors.sort()
    levels, widths, depths = np.array(anchors).T
    y = vertices[:, 1]
    width_factor = np.interp(y, levels, widths)
    depth_factor = np.interp(y, levels, depths)
    x = vertices[:, 0]
    changed = vertices.copy()
    # Shift the arm attachment with the enlarged torso, without stretching
    # the entire arm and hand in proportion to the trunk.
    torso_x = np.clip(x, -shoulder[0], shoulder[0])
    knee = joint_center(vertices, faces, groups, "joint-l-knee")
    leg_center = np.interp(y, [floor, knee[1], hip[1]], [knee[0], knee[0], hip[0]])
    leg_blend = np.clip((hip[1] - .40 - y) / 1.45, 0., 1.)
    local_x = torso_x * (1 - leg_blend) + (x - np.sign(x) * leg_center) * leg_blend
    changed[:, 0] += local_x * (width_factor - 1)
    arm_weight = np.clip((shoulder[0] + .85 - np.abs(x)) / .85, 0., 1.)
    depth_weight = np.maximum(arm_weight, leg_blend)
    changed[:, 2] = .12 + (vertices[:, 2] - .12) * (1 + (depth_factor - 1) * depth_weight)
    if center_shifts:
        center_shifts.extend([(lower[0] - 1.3, 0.), (shoulder[1], 0.)])
        center_shifts.sort()
        shift_levels, shifts = np.array(center_shifts).T
        changed[:, 2] += np.interp(y, shift_levels, shifts) * arm_weight

    personalize_legs(changed, vertices, faces, groups, edges, profile, hip, knee, floor, stature)
    limb_proportions = profile.get("silhouette_limb_ratios", {})
    for limb_name, start_joint, end_joint, position in (
        ("upper_arm_width_fraction", "shoulder", "elbow", .60),
        ("forearm_width_fraction", "elbow", "hand", .45),
    ):
        limb_ratio = limb_proportions.get(limb_name)
        if limb_ratio is None:
            continue
        for side in ("l", "r"):
            start = joint_center(vertices, faces, groups, f"joint-{side}-{start_joint}")
            end = joint_center(vertices, faces, groups, f"joint-{side}-{end_joint}")
            direction = end - start
            along = ((vertices - start) @ direction) / np.dot(direction, direction)
            radial = vertices - (start + along[:, None] * direction)
            radius = np.linalg.norm(radial, axis=1)
            normal = np.array([-direction[1], direction[0], 0.])
            normal /= np.linalg.norm(normal)
            band = (np.abs(along - position) < .12) & (radius < 1.15)
            if np.count_nonzero(band) < 6:
                continue
            base_width = np.ptp(radial[band] @ normal)
            factor = np.clip(limb_ratio * stature * .90 / max(base_width, .01), .85, 1.55)
            taper = np.sin(np.pi * np.clip(along / 1.12, 0., 1.)) ** 1.5
            taper *= np.clip((1.25 - radius) / .30, 0., 1.)
            changed += radial * ((factor - 1) * taper)[:, None]
    head_ratios = profile.get("silhouette_head_ratios", {})
    if head_ratios:
        skin = vertices[used]
        face_band = skin[(skin[:, 1] > top - 1.65) & (skin[:, 1] < top - .70)]
        neck_band = skin[np.abs(skin[:, 1] - (neck_y + .38)) < .12]
        if len(face_band) and len(neck_band):
            head_width = np.clip(head_ratios.get("head_width_fraction", np.ptp(face_band[:, 0]) / stature)
                                 * stature / np.ptp(face_band[:, 0]), .85, 1.35)
            head_depth = np.clip(head_ratios.get("head_depth_fraction", np.ptp(face_band[:, 2]) / stature)
                                 * stature / np.ptp(face_band[:, 2]), .85, 1.25)
            neck_width = np.clip(head_ratios.get("neck_width_fraction", np.ptp(neck_band[:, 0]) / stature)
                                 * stature / np.ptp(neck_band[:, 0]), .88, 1.30)
            head_levels = [neck_y - .22, neck_y + .38, top - 1.65, top]
            head_x = np.interp(y, head_levels, [1., neck_width, head_width, head_width])
            head_z = np.interp(y, head_levels, [1., 1., head_depth, head_depth])
            changed[:, 0] *= head_x
            head_center = float((face_band[:, 2].min() + face_band[:, 2].max()) / 2)
            changed[:, 2] = head_center + (changed[:, 2] - head_center) * head_z
    personalize_height(changed, vertices, faces, groups, profile, floor, top, hip, knee, shoulder)
    return changed, float(shoulder_width), float(lower[1]), measurements


def deform_body(vertices, faces, groups, profile):
    shoulder = joint_center(vertices, faces, groups, "joint-l-shoulder")
    hip = joint_center(vertices, faces, groups, "joint-l-upper-leg")
    torso_height = shoulder[1] - hip[1]
    reference_shoulder = 2 * shoulder[0] / torso_height
    reference_hip = 2 * hip[0] / torso_height
    ratios = profile.get("upper_body_ratios", {})
    shoulder_factor = np.clip(ratios.get("shoulder_to_torso", reference_shoulder) / reference_shoulder, .86, 1.20)
    hip_factor = np.clip(ratios.get("hip_to_torso", reference_hip) / reference_hip, .86, 1.16)
    if profile.get("silhouette_sections"):
        silhouette = deform_silhouette(vertices, faces, groups, profile, shoulder, hip, shoulder_factor)
        if silhouette is not None:
            return silhouette
    y = vertices[:, 1]
    width = np.interp(y, [-8.2, -3.5, hip[1], 2.7, shoulder[1], 6.6, 8.5],
                      [1, 1, hip_factor, (hip_factor + shoulder_factor) / 2,
                       shoulder_factor, 1, 1])
    changed = vertices.copy()
    # Move shoulders without stretching the hands or forearm cross sections.
    changed[:, 0] += np.clip(vertices[:, 0], -shoulder[0], shoulder[0]) * (width - 1)
    # Depth is inferred conservatively because only a front photograph is available.
    changed[:, 2] = 0.12 + (vertices[:, 2] - 0.12) * (1 + (width - 1) * .28)
    return changed, float(shoulder_factor), float(hip_factor), {}


def report_body_proportions(template, shapes, faces, body_faces, groups, used, profile, measurements, scale, floor):
    if not measurements:
        return {}
    joint_report = {}
    template_floor = template[used, 1].min()
    template_height = np.ptp(template[used, 1])
    stature = profile["height_m"]
    ratios = profile.get("silhouette_joint_ratios", {})
    for name, group in (("shoulder", "shoulder"), ("hip", "upper-leg"), ("knee", "knee"), ("ankle", "ankle")):
        old = joint_center(template, faces, groups, f"joint-l-{group}")
        new = joint_center(shapes, faces, groups, f"joint-l-{group}")
        joint_report[name] = {
            "template_height_fraction": float((old[1] - template_floor) / template_height),
            "model_height_fraction": float((new[1] - floor) * scale / stature),
            "photo_height_fraction": ratios.get(f"{name}_height_fraction"),
            "template_span_fraction": float(2 * old[0] / template_height),
            "model_span_fraction": float(2 * new[0] * scale / stature),
            "photo_span_fraction": ratios.get(f"{name}_span_fraction"),
        }
    edges = np.array(sorted({tuple(sorted((a, b))) for face in body_faces
                             for a, b in zip(face, face[1:] + face[:1])}))
    shoulder_x = joint_center(shapes, faces, groups, "joint-l-shoulder")[0]
    for name, measurement in measurements.items():
        photo_level = profile["silhouette_sections"][name].get("height_ratio")
        if photo_level is None:
            continue
        level = floor + photo_level * stature / scale
        try:
            width, depth, _ = torso_section(shapes, edges, level, max(shoulder_x, measurement["estimated_width_m"] / (2 * scale)))
        except ValueError:
            continue
        measurement["photo_height_fraction"] = photo_level
        measurement["model_width_m"] = width * scale
        measurement["model_depth_m"] = depth * scale
    return joint_report

def bind_clothing(path, body, vertex_count):
    lines = path.read_text(encoding="utf-8").splitlines()
    axis_scale = np.ones(3)
    for line in lines:
        fields = line.split()
        if fields and fields[0] in ("x_scale", "y_scale", "z_scale"):
            axis = "xyz".index(fields[0][0])
            axis_scale[axis] = abs(body[int(fields[1]), axis] - body[int(fields[2]), axis]) / float(fields[3])
    start = lines.index("verts 0") + 1
    result = []
    for line in lines[start:]:
        fields = line.split()
        if not fields or fields[0].startswith("#"):
            continue
        if fields[0] == "delete_verts" or len(result) == vertex_count:
            break
        if len(fields) == 1:
            result.append(body[int(fields[0])])
        elif len(fields) == 9:
            indices = [int(i) for i in fields[:3]]
            weights = np.array([float(v) for v in fields[3:6]])
            offset = np.array([float(v) for v in fields[6:9]])
            result.append(weights @ body[indices] + offset * axis_scale)
        else:
            raise ValueError(f"Unexpected clothing binding: {line}")
    if len(result) != vertex_count:
        raise ValueError(f"Binding count {len(result)} disagrees with {vertex_count}")
    return np.array(result)

def plane_perimeter(vertices, faces, y):
    adjacency = defaultdict(dict)
    for face in faces:
        for j in range(1, len(face) - 1):
            tri = vertices[[face[0], face[j], face[j+1]]]
            points = []
            for a, b in zip(tri, np.roll(tri, -1, axis=0)):
                if (a[1] < y) != (b[1] < y):
                    points.append(a + (b-a) * ((y-a[1]) / (b[1]-a[1])))
            if len(points) == 2:
                a, b = (tuple(np.round(point, 6)) for point in points)
                length = float(np.linalg.norm(points[1] - points[0]))
                adjacency[a][b] = length
                adjacency[b][a] = length
    remaining = set(adjacency)
    central_length = 0.
    while remaining:
        todo = [remaining.pop()]
        component = []
        while todo:
            point = todo.pop()
            component.append(point)
            for neighbor in adjacency[point]:
                if neighbor in remaining:
                    remaining.remove(neighbor)
                    todo.append(neighbor)
        xs = [point[0] for point in component]
        if min(xs) <= 0 <= max(xs):
            central_length += sum(sum(adjacency[point].values()) for point in component) / 2
    if central_length <= 0:
        raise ValueError("Could not measure the shirt torso perimeter")
    return central_length

def fit_shirt(vertices, faces, image_profile, scale):
    desired_length = image_profile["shirt_length_m"]
    target_chest = 2 * desired_length * image_profile["chest_width_ratio"]
    target_hem = 2 * desired_length * image_profile["hem_width_ratio"]
    y = vertices[:, 1].copy()
    hi, lo = y.max(), y.min()
    chest_fraction = image_profile.get("chest_measurement_fraction", .5)
    chest_y = hi - np.clip(chest_fraction, .46, .66) * (hi - lo)
    hem_y = lo + 0.38
    chest = scale * plane_perimeter(vertices, faces, chest_y)
    hem = scale * plane_perimeter(vertices, faces, hem_y)
    chest_factor = np.clip(target_chest / chest, 1.02, 1.43)
    hem_factor = np.clip(target_hem / hem, 1.02, 1.44)
    change = vertices.copy()
    upper_y = chest_y + .58 * (hi - chest_y)
    radial_scale = np.interp(y, [lo, hem_y, chest_y, upper_y, hi],
                             [hem_factor, hem_factor, chest_factor, 1.04, 1.00])
    change[:, 0] *= radial_scale
    change[:, 2] = .12 + (change[:, 2] - .12) * radial_scale
    extension = desired_length / scale - (hi-lo)
    lower_weight = np.clip((chest_y-y)/(chest_y-lo), 0, 1)
    change[:, 1] -= extension * lower_weight
    # The photographed shirt has a wider hem than the fitted CC0 template.
    # Apply additional smooth ease so the lower fabric hangs outside the hips.
    ease = (.016/scale) * lower_weight**1.5
    radial = change[:, [0,2]] - np.array([0,.12])
    norm = np.linalg.norm(radial,axis=1)
    norm[norm<1e-7] = 1
    change[:, [0,2]] += radial / norm[:,None] * ease[:,None]
    return change, {
        "requested_length_m": desired_length,
        "length_assumed": image_profile["length_assumed"],
        "target_flat_chest_width_m": target_chest / 2,
        "target_flat_hem_width_m": target_hem / 2,
        "template_chest_perimeter_m": chest,
        "template_hem_perimeter_m": hem,
        "visual_fit_enlarged_to_body": bool(target_chest < chest or target_hem < hem),
        "chest_radial_factor": float(chest_factor),
        "hem_radial_factor": float(hem_factor),
        "vertical_extension_m": float(extension * scale),
    }

def edge_graph(faces):
    counts = Counter()
    adjacent = defaultdict(set)
    for face in faces:
        for a,b in zip(face,face[1:]+face[:1]):
            counts[tuple(sorted((a,b)))] += 1
            adjacent[a].add(b)
            adjacent[b].add(a)
    boundary = defaultdict(set)
    for (a,b),count in counts.items():
        if count == 1:
            boundary[a].add(b)
            boundary[b].add(a)
    seen = set()
    loops = []
    for start in boundary:
        if start in seen:
            continue
        todo = [start]
        loop = []
        while todo:
            index = todo.pop()
            if index in seen:
                continue
            seen.add(index)
            loop.append(index)
            todo.extend(boundary[index] - seen)
        loops.append(loop)
    return adjacent, loops

def ring_weights(adjacent, boundary, rings):
    distance = {v: 0 for v in boundary}
    queue = deque(boundary)
    while queue:
        v = queue.popleft()
        if distance[v] == rings:
            continue
        for n in adjacent[v]:
            if n not in distance:
                distance[n] = distance[v] + 1
                queue.append(n)
    return {v: (1-d/(rings+1))**2 for v,d in distance.items()}

def shape_openings(fitted, faces, body, body_faces, body_groups, scale, image_profile):
    shirt_length = image_profile["shirt_length_m"]
    adj, loops = edge_graph(faces)
    if len(loops) != 4:
        raise ValueError(f"Expected a neck, a hem and two cuffs; got {len(loops)}")
    collar = max(loops,key=lambda ids:fitted[ids,1].mean())
    desired_collar = image_profile.get("collar_width_ratio", .17 / .64) * shirt_length
    current_collar = (fitted[collar,0].max()-fitted[collar,0].min())*scale
    collar_factor = np.clip(desired_collar/current_collar,.78,1.15)
    for i,w in ring_weights(adj,collar,4).items():
        fitted[i,0] *= 1+w*(collar_factor-1)
        front = max(0.0,(fitted[i,2]-.12)/1.0)
        fitted[i,1] += .33*w*front
    cuffs = [loop for loop in loops if abs(fitted[loop,0].mean()) > 1.5]
    flat_sleeve_ratio = image_profile["span_to_length"] - image_profile["chest_width_ratio"]
    # Calibrated on the baseline flat-lay photograph; this approximates the
    # extension of each premade sleeve for other basic short-sleeved shirts.
    sleeve_factor = np.clip(flat_sleeve_ratio / .4651162790697675, .65, 1.6)
    for cuff in cuffs:
        side = "l" if fitted[cuff,0].mean()>0 else "r"
        shoulder = joint_center(body,body_faces,body_groups,f"joint-{side}-shoulder")
        elbow = joint_center(body,body_faces,body_groups,f"joint-{side}-elbow")
        arm_length = np.linalg.norm(elbow - shoulder)
        direction = (elbow - shoulder) / arm_length
        extension = (.055 * sleeve_factor * shirt_length / .64) / scale
        cuff_center = fitted[cuff].mean(axis=0)
        cuff_profile = image_profile.get("sleeve_cuffs", {}).get("image_right" if side == "l" else "image_left")
        if cuff_profile:
            cuff_height = (cuff_profile["inner_point_fraction"][1] + cuff_profile["outer_point_fraction"][1]) / 2
            projection = cuff_profile["projected_span_ratio"]
            measured_length = shirt_length * math.hypot(projection, max(0., cuff_height - .12)) / scale
            desired_end = min(arm_length * .95, measured_length)
            current_end = float(np.dot(cuff_center - shoulder, direction))
            extension = max(extension, desired_end - current_end)
            extension = min(extension, max(.0, arm_length * 1.02 - current_end))
        for i,w in ring_weights(adj,cuff,5).items():
            fitted[i] += direction * extension * w
    return fitted, len(loops)

def to_blender(raw, scale, floor):
    # MakeHuman uses +Y up and +Z front; Blender uses +Z up and -Y front.
    return np.column_stack((raw[:, 0], -raw[:, 2], raw[:, 1]-floor)) * scale

def material(name, rgb, roughness=.8, image=None):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*rgb, 1)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*rgb, 1)
    shader.inputs["Roughness"].default_value = roughness
    if image is not None:
        node = mat.node_tree.nodes.new("ShaderNodeTexImage")
        node.image = bpy.data.images.load(str(image), check_existing=True)
        node.image.pack()
        mat.node_tree.links.new(node.outputs["Color"], shader.inputs["Base Color"])
    return mat

def mesh_object(name, vertices, faces, uvcoords, uvfaces, mat):
    mesh = bpy.data.meshes.new(name + "_geometry")
    mesh.from_pydata(vertices.tolist(), [], faces)
    mesh.update()
    if uvcoords:
        layer = mesh.uv_layers.new(name="UVMap")
        for poly, uv_ids in zip(mesh.polygons, uvfaces):
            for loop, uv_id in zip(poly.loop_indices, uv_ids):
                if uv_id >= 0:
                    layer.data[loop].uv = uvcoords[uv_id]
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    for poly in mesh.polygons:
        poly.use_smooth = True
    return obj

def activate(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

def subdivide(obj, level):
    activate(obj)
    modifier = obj.modifiers.new("Smooth fabric", "SUBSURF")
    modifier.levels = level
    bpy.ops.object.modifier_apply(modifier=modifier.name)

def body_bvh(body):
    return BVHTree.FromPolygons([v.co for v in body.data.vertices],
                                [list(p.vertices) for p in body.data.polygons])

def resolve_clearance(garment, bvh, clearance=.004):
    # Small normal-directed corrections keep the independent surfaces apart.
    # This is geometric fitting; it is not a validated cloth solver.
    corrected = 0
    for _ in range(6):
        changes = 0
        for vertex in garment.data.vertices:
            location, normal, _, distance = bvh.find_nearest(vertex.co)
            if location is None:
                continue
            signed = (vertex.co-location).dot(normal)
            if signed < clearance and distance < .09:
                vertex.co += normal * (clearance-signed)
                changes += 1
        garment.data.update()
        corrected += changes
        if not changes:
            break
    return corrected

def mesh_bvh(obj):
    return BVHTree.FromPolygons([v.co for v in obj.data.vertices], [list(p.vertices) for p in obj.data.polygons])


def match_shirt_outline(garment, image_profile):
    """Keep the lower torso's photographed width profile after binding."""
    coords = np.array([vertex.co[:] for vertex in garment.data.vertices])
    edges = np.array([edge.vertices[:] for edge in garment.data.edges])
    lo, hi = coords[:, 2].min(), coords[:, 2].max()
    starts, ends = coords[edges[:, 0]], coords[edges[:, 1]]

    def width_at(fraction):
        z = hi - fraction * (hi - lo)
        crossing = (starts[:, 2] < z) != (ends[:, 2] < z)
        a, b = starts[crossing], ends[crossing]
        if len(a) < 2:
            return None
        xs = a[:, 0] + (b[:, 0] - a[:, 0]) * (z - a[:, 2]) / (b[:, 2] - a[:, 2])
        return float(np.ptp(xs))

    chest_fraction = image_profile.get("chest_measurement_fraction", .5)
    chest_width = width_at(chest_fraction)
    if not chest_width:
        return {}
    chest_pixels = image_profile["chest_width_ratio"] * image_profile["box_pixels"][3]
    anchors = [(0., 1.), (chest_fraction, 1.)]
    measured = {}
    for key, pixels in image_profile["row_width_pixels"].items():
        fraction = float(key)
        if fraction <= chest_fraction + .02:
            continue
        current = width_at(fraction)
        if not current:
            continue
        desired = chest_width * pixels / chest_pixels
        factor = float(np.clip(desired / current, 1., 1.35))
        anchors.append((fraction, factor))
        measured[key] = {"projected_width_before_m": current, "outline_scale": factor}
    anchors.sort()
    fractions, factors = np.array(anchors).T
    scale = np.interp((hi - coords[:, 2]) / (hi - lo), fractions, factors)
    for vertex, factor in zip(garment.data.vertices, scale):
        vertex.co.x *= factor
    garment.data.update()
    return measured

def resolve_faces(garment, collider, clearance=.006):
    for _ in range(5):
        pairs = collider.overlap(mesh_bvh(garment))
        if not pairs:
            break
        indices = {v for _, face in pairs for v in garment.data.polygons[face].vertices}
        for idx in indices:
            vertex = garment.data.vertices[idx]
            point, normal, _, distance = collider.find_nearest(vertex.co)
            if point is not None and distance < .12:
                signed = (vertex.co-point).dot(normal)
                vertex.co += normal * max(.001, clearance-signed)
        garment.data.update()
    return len(collider.overlap(mesh_bvh(garment)))

def fit_lower_torso(garment, colliders, maximum_z=1.28):
    # Project lower torso cloth outside both skin and trousers at a given height.
    # The sleeve/shoulder area is intentionally excluded.
    coords = np.array([v.co[:] for v in garment.data.vertices])
    origins = np.column_stack((np.zeros(len(coords)),np.full(len(coords),-.015),coords[:,2]))
    radial = coords-origins
    radius_values = np.linalg.norm(radial,axis=1)
    active = (coords[:,2] <= maximum_z) & (radius_values > .025)
    directions = radial / np.maximum(radius_values[:,None],1e-9)
    required = np.zeros(len(coords))
    for index in np.flatnonzero(active):
        origin = Vector(origins[index])
        direction = Vector(directions[index])
        radius = radius_values[index]
        if radius < .025:
            continue
        outer_radius = radius
        for collider in colliders:
            location, _, _, distance = collider.ray_cast(origin,direction,.5)
            if location is not None:
                outer_radius = max(outer_radius,distance+.007)
        required[index] = outer_radius-radius
    minimum = required.copy()
    edges = np.array([e.vertices[:] for e in garment.data.edges])
    first, second = edges.T
    edge_length = np.linalg.norm(coords[first]-coords[second],axis=1)
    # Spread local clearance requirements over nearby vertices before applying
    # them to avoid a visible rim imprint at the trousers' waistband.
    for _ in range(24):
        expanded = required.copy()
        np.maximum.at(expanded,first,required[second]-.21*edge_length)
        np.maximum.at(expanded,second,required[first]-.21*edge_length)
        required = np.where(active,expanded,0)
    counts = np.bincount(np.concatenate((first,second)),minlength=len(coords))
    for _ in range(8):
        sums = np.bincount(first,weights=required[second],minlength=len(coords))
        sums += np.bincount(second,weights=required[first],minlength=len(coords))
        smoothed = .3*required + .7*sums/np.maximum(counts,1)
        required = np.where(active,np.maximum(minimum,smoothed),0)
    moved = coords + directions*required[:,None]
    for index in np.flatnonzero(required>1e-7):
        garment.data.vertices[index].co = moved[index]
    garment.data.update()
    return int(np.count_nonzero(required>1e-7))

def export(output, name, objects):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.export_scene.gltf(filepath=str(output / name), export_format="GLB",
                              use_selection=True, export_extras=True)

def make_preview(output, height):
    bpy.ops.object.select_all(action="DESELECT")
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x = 880
    scene.render.resolution_y = 1120
    scene.render.resolution_percentage = 100
    sh = scene.display.shading
    sh.light = "STUDIO"
    sh.studiolight_rotate_z = .3
    sh.color_type = "MATERIAL"
    sh.show_shadows = True
    sh.show_cavity = True
    sh.cavity_type = "BOTH"
    sh.curvature_ridge_factor = .65
    sh.curvature_valley_factor = .7
    sh.show_specular_highlight = False
    sh.background_type = "WORLD"
    scene.world.color = (.13, .14, .16)
    bpy.ops.object.camera_add()
    camera = bpy.context.object
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = 2.20 * height / 1.75
    scene.camera = camera
    for angle, name in ((0, "front"), (35, "three-quarter"), (90, "side"), (180, "back")):
        rad = math.radians(angle)
        camera.location = (3*math.sin(rad), -3*math.cos(rad), 1.12 * height / 1.75)
        target = Vector((0, 0, .89 * height / 1.75))
        camera.rotation_euler = (target-camera.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(output / f"outfit-{name}.png")
        bpy.ops.render.render(write_still=True)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--analysis", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    assets, analysis, output = args.assets, args.analysis, args.output
    output.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if bpy.context.scene.world is None:
        bpy.context.scene.world = bpy.data.worlds.new("Studio")
    image_profile = json.loads((analysis / "shirt-profile.json").read_text(encoding="utf-8"))
    profile = json.loads((analysis / "person-profile.json").read_text(encoding="utf-8"))
    raw, uv, all_faces, all_uv, groups = read_obj(assets / "base.obj")
    body_faces = [f for f,g in zip(all_faces,groups) if g=="body"]
    body_uv = [f for f,g in zip(all_uv,groups) if g=="body"]
    used = sorted({i for f in body_faces for i in f})
    indices = {old:new for new,old in enumerate(used)}
    template = adult_male_template(raw, assets)
    shapes, shoulder_factor, hip_factor, measurements = deform_body(template, all_faces, groups, profile)
    floor = shapes[used,1].min()
    scale = profile["height_m"] / (shapes[used,1].max()-floor)
    joint_report = report_body_proportions(template, shapes, all_faces, body_faces, groups, used, profile, measurements, scale, floor)
    body = mesh_object("Body", to_blender(shapes[used],scale,floor),
                       [[indices[i] for i in f] for f in body_faces], uv, body_uv,
                       material("Warm neutral mannequin", (.43,.34,.28), .87))
    body["source"] = "MakeHuman CC0 base mesh"
    body["height_m"] = profile["height_m"]
    body["height_assumed"] = profile["height_assumed"]
    body["shoulder_scale_from_photo"] = shoulder_factor
    body["hip_scale_from_photo"] = hip_factor
    body["photo_source"] = profile["source_reference"]
    body["reconstruction_scope"] = ("Photo silhouette based proportions; neutral face and hands, approximate covered anatomy"
                                  if measurements else "Reference proportions; template head, depth, hands and lower body")
    shirt_template, shirt_uv, shirt_faces, shirt_uvfaces, _ = read_obj(assets / "crude_male_shirt.obj")
    fitted = bind_clothing(assets / "elvs_crude_t-shirt_male.mhclo", shapes, len(shirt_template))
    fitted, fit = fit_shirt(fitted, shirt_faces, image_profile, scale)
    fitted, opening_count = shape_openings(fitted, shirt_faces, shapes, all_faces, groups, scale, image_profile)
    shirt = mesh_object("Tshirt", to_blender(fitted,scale,floor), shirt_faces, shirt_uv, shirt_uvfaces,
                        material("Photographed fabric", tuple(image_profile["texture_preview_linear_rgb"]), .9, analysis / "fabric.png"))
    shirt["source_photo"] = image_profile["source_reference"]
    shirt["source_template"] = "Elvaerwyn CC0 MakeHuman crude male T-shirt"
    shirt["length_m"] = fit["requested_length_m"]
    shirt["length_assumed"] = fit["length_assumed"]
    shirt["target_flat_chest_width_m"] = fit["target_flat_chest_width_m"]
    shirt["target_flat_hem_width_m"] = fit["target_flat_hem_width_m"]
    shirt["fit_type"] = "Photo-informed geometry, independent mesh"
    shirt["openings_before_subdivision"] = opening_count
    pants_template, pants_uv, pants_faces, pants_uvfaces, _ = read_obj(assets / "pants_wool.obj")
    pants_fitted = bind_clothing(assets / "toigo_wool_pants.mhclo",shapes,len(pants_template))
    pants = mesh_object("BaseTrousers",to_blender(pants_fitted,scale,floor), pants_faces,pants_uv,pants_uvfaces,
                        material("Charcoal trousers", (.07,.08,.1), .92))
    pants["source_template"] = "MargaretToigo CC0 wool pants"
    subdivide(shirt,2)
    subdivide(pants,1)
    fit["projected_outline"] = match_shirt_outline(shirt, image_profile)
    collider = body_bvh(body)
    pants_corrections=resolve_clearance(pants,collider)
    pants["body_intersection_face_pairs"]=resolve_faces(pants,collider)
    trouser_collider=mesh_bvh(pants)
    lower_torso_height = 1.28 * profile["height_m"]/1.75
    radial_corrections=fit_lower_torso(shirt,[collider,trouser_collider],maximum_z=lower_torso_height)
    shirt_corrections=resolve_clearance(shirt,collider)
    for _ in range(3):
        fit_lower_torso(shirt,[collider,trouser_collider],maximum_z=lower_torso_height)
        resolve_faces(shirt,trouser_collider,clearance=.008)
        resolve_faces(shirt,collider)
    shirt["body_intersection_face_pairs"]=len(collider.overlap(mesh_bvh(shirt)))
    shirt["trousers_intersection_face_pairs"]=len(trouser_collider.overlap(mesh_bvh(shirt)))
    print(f"Shirt corrections={shirt_corrections}, radial={radial_corrections}; trouser corrections={pants_corrections}")
    export(output,"body.glb",[body])
    export(output,"tshirt.glb",[shirt])
    export(output,"outfit.glb",[body,shirt,pants])
    report = {
        "body_vertex_count":len(body.data.vertices),
        "shirt_vertex_count":len(shirt.data.vertices),
        "trousers_vertex_count":len(pants.data.vertices),
        "shoulder_factor":shoulder_factor, "hip_factor":hip_factor,
        "person_profile_applied":profile["source_reference"] != "standard template",
        "body_silhouette_applied": bool(measurements),
        "estimated_torso_sections": measurements,
        "body_joint_proportions": joint_report,
        "shirt_fit":fit,
        "shirt_body_intersection_face_pairs":shirt["body_intersection_face_pairs"],
        "shirt_trousers_intersection_face_pairs":shirt["trousers_intersection_face_pairs"],
        "trousers_body_intersection_face_pairs":pants["body_intersection_face_pairs"],
    }
    (output / "fit-report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps(report,indent=2))
    if args.preview:
        make_preview(output, profile["height_m"])

if __name__ == "__main__":
    main()
