---
language: tr
license: apache-2.0
base_model: dbmdz/bert-base-turkish-cased
pipeline_tag: token-classification
tags: [pii, privacy, ner, turkish]
---

# trpii: names, organisations and addresses in Turkish text

A fine-tuned [BERTurk](https://huggingface.co/dbmdz/bert-base-turkish-cased) that marks personal data. It is
one part of [trpii](https://github.com/haticebaydemir/trpii), which adds rules for numbers, checks checksums
and turns what was found into placeholders. **Use it through trpii.** Alone it is weaker, and the results
below are not its own.

```python
from trpii import Session

session = Session("path/to/this/model")
session.mask("Ben Ayşe Kaya, numaram 0532 123 45 67")
```

There are two versions: the full model (442 MB) and INT8 for ONNX Runtime (112 MB, in the folder `onnx`). They
score almost the same. INT8 is smaller, not faster. trpii takes the full model when PyTorch is installed and
INT8 otherwise.

## Results

trpii with this model, measured once after everything in detection was frozen:

| test | measure | full model | INT8 |
|---|---|---|---|
| 250 invented texts | exact F1 | 0.984 [0.973, 0.993] | 0.981 [0.969, 0.992] |
| 250 invented texts | texts with a leak ↓ | 0.017 [0.000, 0.038] | 0.017 [0.000, 0.038] |
| speech, speech mode | values fully masked | 0.923 [0.895, 0.950] | 0.920 [0.893, 0.948] |
| DialogPII, written | values fully masked | 0.901 [0.879, 0.923] | 0.902 [0.881, 0.923] |
| DialogPII, speech mode | values fully masked | 0.841 [0.812, 0.871] | 0.842 [0.811, 0.872] |

Three trainings with other seeds and all details:
[results](https://github.com/haticebaydemir/trpii/blob/main/docs/results.md).

## Meant for

Masking Turkish text before it goes to an LLM or into a log. It is **not** meant for anonymising data, for
finding people, or for deciding anything about them.

## Limits

- It misses things: about 1 in 10 values in data made by others.
- It was trained and tested on invented text only. Expect lower numbers on real messages.
- Sentence openers such as "Harika" or "Öff" are sometimes taken for a name.
- Names from Arab countries were found slightly less often (-0.011) than common Turkish names.

More: [what trpii does not protect](https://github.com/haticebaydemir/trpii/blob/main/docs/limits.md).

## Training

- 5815 invented texts from 1163 sentence patterns, see the
  [data card](https://github.com/haticebaydemir/trpii/blob/main/docs/data_card.md). No real personal data.
- 2 epochs, learning rate 3e-5, windows of 256 tokens, seed 42, on a GTX 1650 with 4 GB in about 17 minutes.
- The threshold (0.05) was chosen on development data.

## Where the training text comes from

The sentence patterns were written with Claude, a language model by Anthropic. This model only labels words;
it cannot write text or hold a conversation.
