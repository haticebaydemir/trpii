# Data card

## What there is

| part | texts | in the repository | used for |
|---|---|---|---|
| training | 5815, from 1163 patterns | only [199 of the patterns](../data/templates/train_dialog.jsonl) | training the model |
| development | 194 | no | choosing rules and settings |
| test | 250 | [data/reviewed](../data/reviewed) | the last measurement |
| letters | 40 + 40 | [data/letters.jsonl](../data/letters.jsonl), [letters_check.jsonl](../data/letters_check.jsonl) | the LLM experiment |

Outside data: the Turkish part of [DialogPII](https://zenodo.org/records/20863452) (CC BY 4.0), used for
measuring only, never for training. It is not copied here.

## How it was made

1. Claude, a language model by Anthropic, wrote sentences with gaps: `Sayın {KISI_1}, {IBAN_1} hesabınıza…`.
   They cover banking, health, law, insurance, shopping, public services, job applications and everyday chat.
2. Code dropped every sentence that held a literal name or number.
3. Code filled the gaps with invented values. TCKN, VKN, IBAN and card numbers pass their checksums. So every
   label is exact.
4. Part of the training copies was written carelessly on purpose: lower case, capitals, no Turkish letters,
   spelling mistakes.
5. One person checked all 250 test texts one by one, by the
   [labelling rules](../data/ANNOTATION_GUIDELINES.md) (in Turkish). The labels were already filled in by the code.
   This person added a name that the code had missed ("gül de gelir belki"), which also became an example in the
   rules, and found the other labels right.

The letters and 199 of the training patterns (short lines of dialogue) were written with Claude too and
checked by code.

No real personal data was used. A number that passes its checksum can still belong to somebody by chance. Some
texts mention well-known public people, such as writers and singers, in harmless sentences.

## What is shared between training and test

No organisation and no address. Of 139 names in the test set 12 occur in training: famous people and common
first names. No sentence pattern is shared, but 4 of the 250 test
sentences are close to one: at least half of their five-letter pieces are the same.

## Known weaknesses

- Written by one language model, so the texts resemble each other more than real messages do.
- Labels were checked by one person. There is no agreement score.
- `KART`, `VKN`, `PASAPORT` and `IP` have fewer than 10 examples each in the test set.
- The first 120 test texts were seen while the first rules were written. The other 130 were not.

## Format

One JSON object in each line: `id`, `text`, `spans` (each with `start`, `end`,
`label`) and, except in the letters, `meta`. Offsets are Python
character positions.

## Licence

Test set and letters: CC BY 4.0. Whoever wants to train a model on them should first read Anthropic's
[page on training with its outputs](https://support.claude.com/en/articles/12326764-can-i-use-my-outputs-to-train-an-ai-model).
