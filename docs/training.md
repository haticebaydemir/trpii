# Training and measuring

The generated training and development data and the speech recordings are not in the repository. The
reviewed test set is: `data/reviewed`.

## Install

```bash
uv sync --group dev
uv pip install torch --index-url https://download.pytorch.org/whl/cu126   # with an NVIDIA card
uv pip install "transformers>=4.44" accelerate
```

After that use `uv run --no-sync`: a plain `uv sync` removes what you installed by hand.

## Data

`trpii.dataset.clean` reads sentences with gaps, drops those that hold a literal value, and fills the rest
again with new invented values. `--noise` writes a part of the copies carelessly: lower case, capitals, no
Turkish letters, spelling mistakes. The code for this is separate from the robustness test, so that the
test does not measure itself.

```bash
uv run --no-sync python -m trpii.dataset.clean raw/*.jsonl --out train.jsonl --refill 4 --noise 0.45 \
    --exclude data/reviewed/test_all.jsonl dev.jsonl
```

## Training

About 17 minutes on a GTX 1650 with 4 GB:

```bash
uv run --no-sync python -m trpii.model.train train.jsonl --out models/my-model --epochs 2 --seed 42
uv run --no-sync python scripts/export_onnx.py models/my-model     # ONNX and INT8
```

Train with several seeds before you believe a small improvement. Here the seeds alone moved F1 by up to 0.01.

INT8 weights are stored as `uint8` on purpose. With `int8`, processors without VNNI can overflow and give wrong
results without any error.

## Measuring

| command | measures |
|---|---|
| `trpii.eval.ablation` | rules, model and dictionary, one by one, and the spread over seeds |
| `trpii.eval.errors` | lists what was missed |
| `trpii.eval.sensitivity` | the threshold: leaks against needless masks |
| `trpii.eval.robustness` | careless and unusual writing |
| `trpii.eval.fairness` | names of different origin |
| `trpii.eval.speech` | transcripts; recordings are made by `scripts/speech_run.py` |
| `trpii.eval.external` | DialogPII |
| `trpii.eval.answers` | what masking does to the answers of a local LLM |
| `trpii.eval.speed` | time |
| `trpii.eval.final` | the last tests, once |

Each command explains itself at the top of its file. Look at mistakes only in development data. As soon as a
rule is written because of a test mistake, the test no longer tells you anything.
