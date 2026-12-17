"""Stage 2: CLIP 임베딩을 catalog.json의 embedding 필드에 사전 계산해 채운다 (선택).

Baseline(Stage 1)은 이 스크립트 없이도 동작한다. 이 스크립트를 돌려 embedding을
채우면, recommend_clothes의 style 항이 자동으로 Cosine Similarity로 전환된다
(모듈 코드 변경 불필요).

설계 의도:
- torch / open-clip-torch 가 설치돼 있어야 실제 임베딩을 만든다.
- 이미지 파일(data/clothes/images/*)이 있으면 이미지 임베딩, 없으면 의류 설명
  텍스트("<color> <style> <fit> short sleeve t-shirt")의 텍스트 임베딩을 쓴다.
- 결과 벡터는 L2 정규화하여 catalog.json에 리스트로 저장한다.
- 모델 가중치는 Git에 커밋하지 않는다(최초 실행 시 자동 다운로드).

실행 (저장소 루트에서):
    pip install torch open-clip-torch pillow
    python ai/recommendation/embed_catalog.py            # catalog.json 갱신
    python ai/recommendation/embed_catalog.py --dry-run  # 저장하지 않고 미리보기

style_embedding을 런타임에 preferences에 넣으려면 encode_style_text()를 쓴다.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

_ROOT = Path(__file__).resolve().parents[2]
_CATALOG = _ROOT / "data" / "clothes" / "catalog.json"
_MODEL_NAME = "ViT-B-32"
_PRETRAINED = "laion2b_s34b_b79k"


def _l2_normalize(vec: list[float]) -> list[float]:
    norm = math.sqrt(sum(x * x for x in vec))
    return [x / norm for x in vec] if norm else vec


def _style_text(item: dict[str, Any]) -> str:
    parts = [item.get("color"), item.get("style"), item.get("fit"), "short sleeve t-shirt"]
    return " ".join(p for p in parts if p)


def _load_clip():
    """CLIP 모델을 로드한다. 미설치 시 None을 반환한다."""
    try:
        import open_clip  # type: ignore
        import torch  # type: ignore
    except ImportError:
        return None
    model, _, preprocess = open_clip.create_model_and_transforms(
        _MODEL_NAME, pretrained=_PRETRAINED
    )
    model.eval()
    tokenizer = open_clip.get_tokenizer(_MODEL_NAME)
    return {"model": model, "preprocess": preprocess, "tokenizer": tokenizer, "torch": torch, "open_clip": open_clip}


def _embed_item(clip: dict, item: dict[str, Any]) -> list[float]:
    torch = clip["torch"]
    model = clip["model"]
    img_path = _ROOT / item.get("image_path", "")
    with torch.no_grad():
        if img_path.is_file():
            from PIL import Image  # type: ignore
            image = clip["preprocess"](Image.open(img_path).convert("RGB")).unsqueeze(0)
            feat = model.encode_image(image)
        else:
            tokens = clip["tokenizer"]([_style_text(item)])
            feat = model.encode_text(tokens)
    vec = feat[0].tolist()
    return _l2_normalize(vec)


def encode_style_text(text: str) -> list[float] | None:
    """런타임에 사용자 선호 스타일 텍스트를 임베딩한다. CLIP 미설치 시 None."""
    clip = _load_clip()
    if clip is None:
        return None
    torch = clip["torch"]
    with torch.no_grad():
        tokens = clip["tokenizer"]([text])
        feat = clip["model"].encode_text(tokens)
    return _l2_normalize(feat[0].tolist())


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="저장하지 않고 결과만 출력")
    parser.add_argument("--catalog", type=Path, default=_CATALOG)
    args = parser.parse_args()

    clip = _load_clip()
    if clip is None:
        print(
            "CLIP(torch, open-clip-torch)이 설치되어 있지 않습니다.\n"
            "Baseline은 그대로 동작합니다. Stage 2를 쓰려면:\n"
            "    pip install torch open-clip-torch pillow",
            file=sys.stderr,
        )
        return 1

    catalog = json.loads(args.catalog.read_text(encoding="utf-8-sig"))
    dim = None
    for item in catalog:
        vec = _embed_item(clip, item)
        dim = len(vec)
        item["embedding"] = vec
        src = "image" if (_ROOT / item.get("image_path", "")).is_file() else "text"
        print(f"  {item['id']}: embedded ({src}, dim={dim})")

    if args.dry_run:
        print(f"[dry-run] {len(catalog)}개 임베딩 계산 완료 (dim={dim}). 저장하지 않음.")
        return 0

    args.catalog.write_text(
        json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"catalog 저장 완료: {args.catalog} ({len(catalog)}개, dim={dim})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
