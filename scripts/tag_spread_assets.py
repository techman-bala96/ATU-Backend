"""Tag sample stills with CLIP zero-shot and write asset_tags.json.

A tag is kept only when its best prompt beats both an absolute cosine floor
and the negative prompt "an unrelated photograph with none of these objects"
by a fixed margin. Nothing is typed in by hand.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import open_clip
import torch
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.template_library.subject_tags import PROMPTS, TAGS_PATH  # noqa: E402

SAMPLE_DIR = ROOT / "fixtures" / "spread_library" / "sample_images"
NEGATIVE = "an unrelated photograph with none of these ritual objects"
FLOOR = 0.24
MARGIN = 0.035

SYNTHETIC = {
    "fit-vilakku-flowers.jpg",
    "fit-vilakku-flowers-wide.jpg",
    "fit-kuthuvilakku.jpg",
    "fit-nilavilakku.jpg",
    "fit-coconut-kalasam.jpg",
    "fit-corporate-stage-decor.jpg",
    "fit-wedding-venue-building.jpg",
    "fit-wedding-thambalam-plate.jpg",
}


def main() -> None:
    device = "cpu"
    model, _, preprocess = open_clip.create_model_and_transforms("ViT-B-32", pretrained="openai")
    model = model.to(device).eval()
    tokenizer = open_clip.get_tokenizer("ViT-B-32")
    labels: list[tuple[str, str]] = [(tag, prompt) for tag, prompts in PROMPTS.items() for prompt in prompts]
    labels.append(("__none__", NEGATIVE))
    tokens = tokenizer([prompt for _tag, prompt in labels]).to(device)
    with torch.no_grad():
        text = model.encode_text(tokens)
        text = text / text.norm(dim=-1, keepdim=True)

    assets = {}
    files = sorted(SAMPLE_DIR.glob("*.jpg"))
    for path in files:
        image = Image.open(path).convert("RGB")
        width, height = image.size
        crops = [
            image,
            image.crop((0, 0, width, height // 2)),
            image.crop((0, height // 2, width, height)),
            image.crop((0, 0, width // 2, height)),
            image.crop((width // 2, 0, width, height)),
            image.crop((width // 4, height // 4, 3 * width // 4, 3 * height // 4)),
        ]
        best: dict[str, float] = {}
        for crop in crops:
            tensor = preprocess(crop).unsqueeze(0).to(device)
            with torch.no_grad():
                features = model.encode_image(tensor)
                features = features / features.norm(dim=-1, keepdim=True)
                scores = (features @ text.T).squeeze(0).tolist()
            for (tag, _prompt), score in zip(labels, scores):
                best[tag] = max(best.get(tag, -1.0), float(score))
        negative = best.pop("__none__")
        kept = sorted(tag for tag, score in best.items() if score >= FLOOR and score >= negative + MARGIN)
        assets[path.name] = {
            "source": "synthetic" if path.name in SYNTHETIC else "library",
            "tags": kept,
            "scores": {tag: round(score, 4) for tag, score in sorted(best.items(), key=lambda item: -item[1])},
            "negative": round(negative, 4),
        }
        print(f"{path.name:42} {kept}")
    payload = {
        "model": "open_clip ViT-B-32 openai",
        "method": "zero-shot cosine on the full frame and five crops, max over prompts, floor 0.24 and 0.035 above the negative prompt",
        "floor": FLOOR,
        "margin": MARGIN,
        "assets": assets,
    }
    TAGS_PATH.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print("wrote", TAGS_PATH)


if __name__ == "__main__":
    main()
