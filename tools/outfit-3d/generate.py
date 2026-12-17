"""Generate independently loadable 3D body and basic T-shirt models."""
import argparse
import json
import os
import shutil
import subprocess
from pathlib import Path

from assets import (DEFAULT_CACHE, PERSON_SAMPLE_PAGE, SHIRT_SAMPLE_PAGE,
                    geometry, pose_weights, sample_images)

TOOL = Path(__file__).resolve().parent


def blender_executable(explicit):
    if explicit:
        candidates = [explicit]
    elif os.environ.get("BLENDER_EXECUTABLE"):
        candidates = [os.environ["BLENDER_EXECUTABLE"]]
    else:
        candidates = [shutil.which("blender")]
        if os.name == "nt":
            root = Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Blender Foundation"
            candidates.extend(str(path) for path in sorted(root.glob("Blender */blender.exe"), reverse=True))
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return str(Path(candidate).resolve())
        if candidate:
            resolved = shutil.which(candidate)
            if resolved:
                return resolved
    raise FileNotFoundError("Blender 5.0 executable not found. Pass --blender or set BLENDER_EXECUTABLE.")


def positive_measurement(value, default, limits, label):
    chosen = default if value is None else value
    if not limits[0] <= chosen <= limits[1]:
        raise ValueError(f"{label} must be between {limits[0]} and {limits[1]} metres")
    return chosen


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample", action="store_true", help="Download and use the public reference photos")
    parser.add_argument("--person", type=Path, help="Front-facing photograph of a person; omit for the standard adult male")
    parser.add_argument("--side", type=Path, action="append", default=[], help="Side photograph of the same person (repeat for both sides)")
    parser.add_argument("--back", type=Path, help="Back-facing photograph of the same person")
    parser.add_argument("--shirt", type=Path, help="Basic short-sleeved T-shirt photograph or transparent PNG")
    parser.add_argument("--mask", type=Path, help="Optional white-foreground/black-background shirt mask")
    parser.add_argument("--height", type=float, help="Body height in metres; default assumption 1.75")
    parser.add_argument("--shirt-length", type=float, help="Collar-to-hem shirt length in metres; default assumption .64")
    parser.add_argument("--blender", help="Path to the installed Blender 5.0 executable")
    parser.add_argument("--cache", type=Path, default=DEFAULT_CACHE,
                        help="Directory for the free model weights and extracted geometry")
    parser.add_argument("--output", type=Path, required=True, help="New output directory containing the GLBs and reports")
    parser.add_argument("--preview", action="store_true", help="Also render front, angled and back previews with Blender")
    args = parser.parse_args()
    if args.sample and (args.person or args.shirt or args.mask or args.side or args.back):
        parser.error("--sample cannot be combined with custom photographs or mask")
    if (args.side or args.back) and not args.person:
        parser.error("--side and --back require a front photograph via --person")
    if not args.sample and args.shirt is None:
        parser.error("Provide --shirt or --sample")
    return parser, args


def run(args):
    from analyze_images import analyze_person, analyze_shirt, write_profile
    from verify_outfit import verify

    height = positive_measurement(args.height, 1.75, (1.45, 2.05), "Height")
    shirt_length = positive_measurement(args.shirt_length, .64, (.48, .80), "Shirt length")
    blender = blender_executable(args.blender)
    output = args.output.resolve()
    if output.exists():
        raise FileExistsError(f"Choose a new output directory: {output}")
    if args.sample:
        person, shirt = sample_images(args.cache.resolve())
        person_reference, shirt_reference = PERSON_SAMPLE_PAGE, SHIRT_SAMPLE_PAGE
    else:
        person, shirt = args.person, args.shirt
        person_reference, shirt_reference = "user-provided photo", "user-provided photo"
        for path in (person, shirt, args.mask, *args.side, args.back):
            if path is not None and not path.is_file():
                raise FileNotFoundError(path)
    asset_path = geometry(args.cache.resolve())
    pose_model = pose_weights(args.cache.resolve()) if person else None
    output.mkdir(parents=True)
    analysis = output / "analysis"
    analysis.mkdir()
    image_profile = analyze_shirt(shirt, args.mask, analysis, shirt_length,
                                  args.shirt_length is None, shirt_reference)
    person_profile = analyze_person(person, pose_model, height, args.height is None, person_reference,
                                    side_images=args.side, back_image=args.back)
    write_profile(analysis, "shirt-profile.json", image_profile)
    write_profile(analysis, "person-profile.json", person_profile)
    command = [blender, "-b", "--factory-startup", "--python-exit-code", "1",
               "--python", str(TOOL / "build_outfit.py"), "--",
               "--assets", str(asset_path), "--analysis", str(analysis),
               "--output", str(output)]
    if args.preview:
        command.append("--preview")
    subprocess.run(command, check=True)
    result = verify(output, height)
    fit = json.loads((output / "fit-report.json").read_text(encoding="utf-8"))
    collisions = {key: value for key, value in fit.items() if key.endswith("intersection_face_pairs")}
    if any(collisions.values()):
        print(f"Fit warning: residual intersecting mesh-face pairs: {collisions}")
    print(f"Verified {len(result['glbs'])} GLB files at {output}")


def main():
    parser, args = arguments()
    try:
        run(args)
    except (OSError, ValueError, subprocess.CalledProcessError, AssertionError) as error:
        parser.exit(1, f"Outfit generation failed: {error}\n")


if __name__ == "__main__":
    main()
