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

def deform_body(vertices, faces, groups, profile):
    shoulder = joint_center(vertices, faces, groups, "joint-l-shoulder")
    hip = joint_center(vertices, faces, groups, "joint-l-upper-leg")
    torso_height = shoulder[1] - hip[1]
    reference_shoulder = 2 * shoulder[0] / torso_height
    reference_hip = 2 * hip[0] / torso_height
    ratios = profile.get("upper_body_ratios", {})
    shoulder_factor = np.clip(ratios.get("shoulder_to_torso", reference_shoulder) / reference_shoulder, .86, 1.20)
    hip_factor = np.clip(ratios.get("hip_to_torso", reference_hip) / reference_hip, .86, 1.16)
    y = vertices[:, 1]
    width = np.interp(y, [-8.2, -3.5, hip[1], 2.7, shoulder[1], 6.6, 8.5],
                      [1, 1, hip_factor, (hip_factor + shoulder_factor) / 2,
                       shoulder_factor, 1, 1])
    changed = vertices.copy()
    # Move shoulders without stretching the hands or forearm cross sections.
    changed[:, 0] += np.clip(vertices[:, 0], -shoulder[0], shoulder[0]) * (width - 1)
    # Depth is inferred conservatively because only a front photograph is available.
    changed[:, 2] = 0.12 + (vertices[:, 2] - 0.12) * (1 + (width - 1) * .28)
    return changed, float(shoulder_factor), float(hip_factor)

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
    length = 0.0
    for face in faces:
        for j in range(1, len(face) - 1):
            tri = vertices[[face[0], face[j], face[j+1]]]
            points = []
            for a, b in zip(tri, np.roll(tri, -1, axis=0)):
                if (a[1] < y) != (b[1] < y):
                    points.append(a + (b-a) * ((y-a[1]) / (b[1]-a[1])))
            if len(points) == 2 and abs((points[0][0]+points[1][0])/2) < 2.2:
                length += np.linalg.norm(points[1]-points[0])
    return length

def fit_shirt(vertices, faces, image_profile, scale):
    desired_length = image_profile["shirt_length_m"]
    target_chest = 2 * desired_length * image_profile["chest_width_ratio"]
    target_hem = 2 * desired_length * image_profile["hem_width_ratio"]
    y = vertices[:, 1].copy()
    hi, lo = y.max(), y.min()
    chest_y = 4.08
    hem_y = lo + 0.38
    chest = scale * plane_perimeter(vertices, faces, chest_y)
    hem = scale * plane_perimeter(vertices, faces, hem_y)
    chest_factor = np.clip(target_chest / chest, 1.02, 1.43)
    hem_factor = np.clip(target_hem / hem, 1.02, 1.44)
    change = vertices.copy()
    radial_scale = np.interp(y, [lo, hem_y, chest_y, 5.15, hi],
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
    # The flat-lay source has a round opening about 350 px across a 1419 px length.
    desired_collar = .17 * shirt_length / .64
    current_collar = (fitted[collar,0].max()-fitted[collar,0].min())*scale
    collar_factor = np.clip(desired_collar/current_collar,.73,1)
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
        direction = (elbow-shoulder)/np.linalg.norm(elbow-shoulder)
        for i,w in ring_weights(adj,cuff,5).items():
            fitted[i] += direction * ((.055 * sleeve_factor * shirt_length / .64) / scale)*w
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
    for angle, name in ((0, "front"), (35, "three-quarter"), (180, "back")):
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
    shapes, shoulder_factor, hip_factor = deform_body(adult_male_template(raw, assets), all_faces, groups, profile)
    floor = shapes[used,1].min()
    scale = profile["height_m"] / (shapes[used,1].max()-floor)
    body = mesh_object("Body", to_blender(shapes[used],scale,floor),
                       [[indices[i] for i in f] for f in body_faces], uv, body_uv,
                       material("Warm neutral mannequin", (.43,.34,.28), .87))
    body["source"] = "MakeHuman CC0 base mesh"
    body["height_m"] = profile["height_m"]
    body["height_assumed"] = profile["height_assumed"]
    body["shoulder_scale_from_photo"] = shoulder_factor
    body["hip_scale_from_photo"] = hip_factor
    body["photo_source"] = profile["source_reference"]
    body["reconstruction_scope"] = "Reference proportions; template head, depth, hands and lower body"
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
