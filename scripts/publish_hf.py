"""Put the model on Hugging Face and check that it works from there.

    hf auth login                      # once; asks for a token with write access
    python scripts/publish_hf.py models/berturk-v5-s42 models/berturk-v5-s42-int8

The repository is created private. Making it public is done by hand on the website, after a look at
the page. One repository holds both versions, the INT8 one in the folder "onnx": whoever has PyTorch
gets the full model, everybody else INT8.
"""

from __future__ import annotations

import argparse
import shutil
import sys
import tempfile
from pathlib import Path

from huggingface_hub import HfApi

from trpii import Session
from trpii.model.infer import ModelDetector, OnnxDetector
from trpii.pipeline import THRESHOLD

CARD = Path(__file__).parents[1] / "docs" / "model_card.md"
FULL = ["config.json", "model.safetensors", "tokenizer.json", "tokenizer_config.json"]
SMALL = ["config.json", "model.onnx", "tokenizer.json"]
TEXT = "Ben Ayşe Kaya. Eşim Ahmet'in randevusu için 0532 123 45 67'yi arayın."
MASKED = "Ben [KISI_1]. Eşim [KISI_2]'in randevusu için [TELEFON_1]'yi arayın."


def collect(full: Path, small: Path, repo: str, to: Path) -> None:
    """Only the files somebody needs; nothing else of the training folder."""
    wanted = [(full / name, to / name) for name in FULL]
    wanted += [(small / name, to / "onnx" / name) for name in SMALL]
    if missing := [str(source) for source, _ in wanted if not source.is_file()]:
        raise SystemExit("bulunamadı: " + ", ".join(missing))
    (to / "onnx").mkdir()
    for source, target in wanted:
        shutil.copy(source, target)
    card = CARD.read_text(encoding="utf-8")
    if "path/to/this/model" not in card:
        raise SystemExit(f"{CARD} içinde model adı için yer yok")
    card = card.replace("path/to/this/model", repo)
    (to / "README.md").write_text(card, encoding="utf-8", newline="\n")


def check(kind: type[ModelDetector] | type[OnnxDetector], repo: str, title: str) -> None:
    """Load it by its name, as a user does. This downloads it."""
    model = kind(repo)
    model.threshold = THRESHOLD
    got = Session(model).mask(TEXT)
    if got != MASKED:
        raise SystemExit(f"{title}: beklenmeyen sonuç\n  {got}")
    print(f"{title}: doğru")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("full", type=Path)
    ap.add_argument("small", type=Path)
    ap.add_argument("--name", default="trpii")
    ap.add_argument("--dry-run", action="store_true", help="hazırla ve göster, yükleme")
    a = ap.parse_args()

    api = HfApi()
    user = "KULLANICI" if a.dry_run else api.whoami()["name"]
    repo = f"{user}/{a.name}"
    with tempfile.TemporaryDirectory() as made:
        folder = Path(made)
        collect(a.full, a.small, repo, folder)
        print(f"{repo} (gizli)")
        for path in sorted(p for p in folder.rglob("*") if p.is_file()):
            print(f"  {path.relative_to(folder).as_posix()}  {path.stat().st_size / 1e6:.1f} MB")
        if a.dry_run:
            return 0
        api.create_repo(repo, private=True, exist_ok=True)
        if not api.model_info(repo).private:
            raise SystemExit(f"{repo} zaten herkese açık; hiçbir şey yüklenmedi")
        api.upload_folder(repo_id=repo, folder_path=folder, commit_message="trpii v0.1 model")

    check(ModelDetector, repo, "tam model")
    check(OnnxDetector, repo, "INT8")
    print(f"yüklendi, gizli: https://huggingface.co/{repo}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
