"""Prepare the bundled CC0 geometry and the optional free MediaPipe model."""
import hashlib
import tempfile
import urllib.request
import zipfile
from pathlib import Path

TOOL = Path(__file__).resolve().parent
DEFAULT_CACHE = TOOL / ".cache"
GEOMETRY_FILES = (
    "base.obj",
    "african-male-young.target",
    "asian-male-young.target",
    "caucasian-male-young.target",
    "crude_male_shirt.obj",
    "elvs_crude_t-shirt_male.mhclo",
    "pants_wool.obj",
    "toigo_wool_pants.mhclo",
)
POSE_MODEL = (
    "https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/latest/pose_landmarker_lite.task",
    "59929e1d1ee95287735ddd833b19cf4ac46d29bc7afddbbf6753c459690d574a",
)
PERSON_SAMPLE = (
    "https://upload.wikimedia.org/wikipedia/commons/c/c3/Man-standing.jpg",
    "cc1575da1c5ce13ec1ed67a548c67a210b033a99d4da2ddf0cf72272498ae7a6",
)
SHIRT_SAMPLE = (
    "https://upload.wikimedia.org/wikipedia/commons/0/0f/T-shirt2.jpg",
    "77f7caa3b19fad9231f777a9d0623a1a4d3fe609a7456c63309f60e65e95c25f",
)
PERSON_SAMPLE_PAGE = "https://commons.wikimedia.org/wiki/File:Man-standing.jpg"
SHIRT_SAMPLE_PAGE = "https://commons.wikimedia.org/wiki/File:T-shirt2.jpg"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def download(cache, filename, resource):
    url, expected = resource
    cache.mkdir(parents=True, exist_ok=True)
    destination = cache / filename
    if destination.is_file() and digest(destination) == expected:
        return destination
    print(f"Downloading {filename} from {url}", flush=True)
    request = urllib.request.Request(url, headers={"User-Agent": "KIROTON-E-Outfit3D/1.0"})
    with tempfile.NamedTemporaryFile(dir=cache, delete=False) as temporary:
        staging = Path(temporary.name)
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                for chunk in iter(lambda: response.read(256 * 1024), b""):
                    temporary.write(chunk)
                    if temporary.tell() > 16 * 1024 * 1024:
                        raise ValueError(f"Unexpected size for {filename}")
        except Exception:
            temporary.close()
            staging.unlink(missing_ok=True)
            raise
    try:
        if digest(staging) != expected:
            raise ValueError(f"Checksum mismatch for {filename}; the upstream file may have changed")
        staging.replace(destination)
    finally:
        staging.unlink(missing_ok=True)
    return destination


def geometry(cache):
    directory = cache / "geometry"
    directory.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(TOOL / "assets" / "makehuman-cc0.zip") as archive:
        for name in GEOMETRY_FILES:
            content = archive.read(name)
            file = directory / name
            if not file.is_file() or file.read_bytes() != content:
                file.write_bytes(content)
    return directory


def sample_images(cache):
    person = download(cache, "body-reference.jpg", PERSON_SAMPLE)
    shirt = download(cache, "tshirt-source.jpg", SHIRT_SAMPLE)
    return person, shirt


def pose_weights(cache):
    return download(cache, "pose_landmarker_lite.task", POSE_MODEL)
