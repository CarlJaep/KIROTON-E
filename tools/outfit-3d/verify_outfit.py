"""Independent read-back of generated GLBs using trimesh."""
import json
import argparse
import struct
from collections import defaultdict
from pathlib import Path

import numpy as np
import trimesh
from PIL import Image

def gltf_json(path):
    with path.open("rb") as stream:
        header = stream.read(20)
        magic, version, length, json_length, chunk_type = struct.unpack("<4sIII4s",header)
        assert magic == b"glTF" and version == 2 and chunk_type == b"JSON"
        assert length == path.stat().st_size
        return json.loads(stream.read(json_length))

def boundary_components(mesh):
    mesh = mesh.copy()
    mesh.merge_vertices(merge_tex=True,merge_norm=True)
    counts = np.bincount(mesh.edges_unique_inverse)
    boundary = mesh.edges_unique[counts==1]
    adjacency = defaultdict(set)
    for a,b in boundary:
        adjacency[a].add(b)
        adjacency[b].add(a)
    visited, loops = set(), []
    for start in adjacency:
        if start in visited:
            continue
        stack=[start]
        size=0
        while stack:
            vertex=stack.pop()
            if vertex in visited:
                continue
            visited.add(vertex)
            size += 1
            stack.extend(adjacency[vertex]-visited)
        loops.append(size)
    return loops

def verify(models, height):
    files = {}
    scenes = {}
    expected = {"body.glb": {"Body"},
                "tshirt.glb": {"Tshirt"},
                "outfit.glb": {"Body","Tshirt","BaseTrousers"}}
    for name,nodes in expected.items():
        path=models/name
        doc=gltf_json(path)
        mesh_nodes={n["name"] for n in doc["nodes"] if "mesh" in n}
        assert nodes == mesh_nodes, (name,mesh_nodes)
        scene=trimesh.load_scene(path,process=False)
        scenes[name]=scene
        files[name]={
            "size":path.stat().st_size,
            "mesh_nodes":sorted(mesh_nodes),
            "triangles":sum(len(g.faces) for g in scene.geometry.values()),
            "bounds":scene.bounds.tolist(),
            "embedded_images":len(doc.get("images",[])),
        }
    body=scenes["body.glb"]
    shirt=scenes["tshirt.glb"]
    combined=scenes["outfit.glb"]
    assert abs(body.extents[1]-height)<1e-5, body.extents
    assert files["tshirt.glb"]["embedded_images"]>=1
    for node, individual in [("Body",body),("Tshirt",shirt)]:
        trans, key = combined.graph[node]
        trans2,key2 = individual.graph[node]
        one=combined.geometry[key]
        two=individual.geometry[key2]
        assert np.allclose(trans,trans2)
        assert np.array_equal(one.faces,two.faces)
        assert np.allclose(one.vertices,two.vertices)
    _,shirt_key = shirt.graph["Tshirt"]
    shirt_mesh = shirt.geometry[shirt_key]
    loops = boundary_components(shirt_mesh)
    assert len(loops)==4, loops
    texture = shirt_mesh.visual.material.baseColorTexture
    assert texture is not None
    median_rgb = np.median(np.asarray(texture.convert("RGB")), axis=(0, 1))
    source_texture = models / "analysis" / "fabric.png"
    if source_texture.is_file():
        with Image.open(source_texture) as expected:
            expected_rgb = np.median(np.asarray(expected.convert("RGB")), axis=(0, 1))
        assert np.allclose(median_rgb, expected_rgb, atol=2), (median_rgb, expected_rgb)
    result={"glbs":files,"shirt_open_boundary_components":loops,
            "matching_coordinates_and_geometry":True,
            "shirt_texture_median_srgb": median_rgb.tolist(),
            "body_height_m":float(body.extents[1])}
    (models/"glb-verification.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    return result

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("models", type=Path)
    parser.add_argument("--height", type=float, default=1.75)
    args = parser.parse_args()
    print(json.dumps(verify(args.models,args.height),indent=2))
