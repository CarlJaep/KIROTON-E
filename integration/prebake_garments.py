"""Prebake catalog garments (M5, Task 7.2): data/clothes/catalog.json -> data/garments_glb/<id>.glb.

Runs the real Garment_Adapter for every catalog item whose image exists, so
``POST /api/garment {catalog_id}`` returns instantly during the demo.
Requires the tools/outfit-3d virtualenv and Blender 5.0 (see integration/README.md).

    python integration/prebake_garments.py            # skip items that already have a GLB
    python integration/prebake_garments.py --force    # rebuild all
    python integration/prebake_garments.py ts_001 ts_002
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from integration.garment_adapter import REPO, GarmentError, generate_garment_model  # noqa: E402

CATALOG = REPO / "data" / "clothes" / "catalog.json"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("ids", nargs="*", help="catalog ids (default: all)")
    parser.add_argument("--force", action="store_true", help="rebuild existing GLBs")
    args = parser.parse_args()

    items = json.loads(CATALOG.read_text(encoding="utf-8"))
    if args.ids:
        items = [item for item in items if item["id"] in set(args.ids)]
    failed = 0
    for item in items:
        target = REPO / item.get("glb_path", f"data/garments_glb/{item['id']}.glb")
        image = REPO / item["image_path"]
        if target.is_file() and not args.force:
            print(f"skip    {item['id']}: {target.relative_to(REPO)} exists")
            continue
        if not image.is_file():
            print(f"MISSING {item['id']}: image {image.relative_to(REPO)} not found")
            failed += 1
            continue
        try:
            result = generate_garment_model(str(image), item.get("size_chart"),
                                            category=item.get("category"), mode="real")
        except GarmentError as error:
            print(f"REJECT  {item['id']}: {error.code} - {error.message}")
            failed += 1
            continue
        if result["source"] != "generated":
            # Never copy the shared fallback model as if it were this garment.
            print(f"FAIL    {item['id']}: {result['fallback_reason']}")
            failed += 1
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(result["model_path"], target)
        print(f"ok      {item['id']}: {target.relative_to(REPO)} "
              f"({result['size_source']}, {result['elapsed_ms'] / 1000:.1f}s)")
    print(f"done: {len(items) - failed} ok/skipped, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
