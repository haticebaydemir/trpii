# Results

All numbers come from commands in this repository. Tables as they were printed: [data/final.md](../data/final.md)
(last tests), [data/answers_12b.md](../data/answers_12b.md) and [data/answers.md](../data/answers.md) (LLM
experiment), [data/fairness.md](../data/fairness.md) (names by origin).

## How the last tests were done

- Detection code, model and threshold were fixed first. Then every test ran **once**, and nothing in detection
  was changed afterwards.
- The number to report was chosen before: the mean over three trainings that differ only in their
  random seed. The published model is seed 42, also chosen before.
- Rules, training data and settings were changed only by looking at development data.
- Square brackets: 95% interval, from drawing whole texts, recordings or dialogues again.

What this does not hide:

- The first 120 of the 250 test texts were seen while the first rules were written. The other 130 were
  not, so they are shown on their own.
- An earlier model was measured on the test set and on the speech test too. Those results were not used
  to choose anything.
- The threshold did not follow the plan. The rule for accepting the new model, written before its
  results, allowed at most 1 more needless mask in 1000 words. At the old threshold (0.02) it was 1.17.
  At 0.05 all conditions held, but 0.05 was proposed **after** seeing the development results.

## Test set: 250 invented texts

| | mean of 3 trainings | published model | INT8 |
|---|---|---|---|
| exact F1 | 0.980 ± 0.004 | 0.984 [0.973, 0.993] | 0.981 [0.969, 0.992] |
| characters of personal data masked | 0.997 ± 0.001 | 0.998 [0.995, 1.000] | 0.998 [0.995, 1.000] |
| texts with a leak ↓ | 0.025 ± 0.007 | 0.017 [0.000, 0.038] | 0.017 [0.000, 0.038] |

Rules alone: F1 0.513, texts with a leak 0.926.

The 130 texts that were never seen while writing rules:

| | mean of 3 trainings | published model | INT8 |
|---|---|---|---|
| exact F1 | 0.990 ± 0.005 | 0.996 [0.986, 1.000] | 0.992 [0.978, 1.000] |
| texts with a leak ↓ | 0.004 ± 0.007 | 0 of 87 | 0 of 87 |

0 of 87 does not mean zero. With so few texts the true rate can be as high as about 3%.

F1 by kind, published model, 250 texts:

| kind | F1 | number | | kind | F1 | number |
|---|---|---|---|---|---|---|
| `KISI` name | 1.00 | 184 | | `DOGUM_TARIHI` date of birth | 1.00 | 14 |
| `KURUM` organisation | 0.94 | 73 | | `PLAKA` licence plate | 1.00 | 14 |
| `TELEFON` phone | 1.00 | 33 | | `KART` card | 0.92 | 7 |
| `ADRES` address | 0.98 | 28 | | `VKN` tax number | 1.00 | 7 |
| `EPOSTA` e-mail | 1.00 | 26 | | `PASAPORT` passport | 1.00 | 5 |
| `TCKN` national ID | 1.00 | 23 | | `IP` | 1.00 | 4 |
| `IBAN` | 0.97 | 20 | | | | |

Kinds with fewer than 10 examples say little.

## Data made by others: DialogPII

The Turkish part of [DialogPII](https://zenodo.org/records/20863452) (CC BY 4.0): invented dialogues,
also read by a synthetic voice and transcribed with Whisper. Half of the dialogues were used for
development. The other half, 75 dialogues, was kept closed until the end.

| values fully masked | mean of 3 trainings | published model | INT8 |
|---|---|---|---|
| written | 0.911 ± 0.009 | 0.901 [0.879, 0.923] | 0.902 [0.881, 0.923] |
| transcript, text mode | 0.829 ± 0.008 | 0.823 [0.794, 0.853] | 0.824 [0.794, 0.855] |
| transcript, speech mode | 0.847 ± 0.008 | 0.841 [0.812, 0.871] | 0.842 [0.811, 0.872] |

By kind, written, published model: name 0.98, e-mail 0.83, organisation 0.79, address 0.69, phone 0.69.
Words masked without need: 0.7 in 1000.

On the development half the mean was higher: 0.920 written, 0.872 in speech mode.

Part of the gap is a different definition. In the development half, with an earlier model, nearly every
missed address was a street or district name on its own, and more than half of the missed organisations were general words
("devlet hastanesi") or product brands; [our labelling rules](../data/ANNOTATION_GUIDELINES.md) do not
count these. The scoring was not changed, and the closed half was not examined. Their label `CODE`
(any number that identifies something, such as a policy number) is left out of the total: trpii does not
look for such numbers and finds 0.24 of them.

## Speech

Test texts were turned into spoken form, read by a synthetic voice (Piper) and transcribed with
`faster-whisper` (`large-v3-turbo`). Half of the recordings sound like a phone line. 208 recordings.

| values fully masked | mean of 3 trainings | published model | INT8 |
|---|---|---|---|
| text mode | 0.803 ± 0.004 | 0.807 [0.762, 0.849] | 0.804 [0.760, 0.846] |
| speech mode | 0.919 ± 0.006 | 0.923 [0.895, 0.950] | 0.920 [0.893, 0.948] |

Published model, speech mode: clean sound 0.951, phone line 0.892. Numbers and e-mails: 95 of 109, in
text mode 54 of 109. Weakest: e-mail 0.79 and phone 0.83. Values that the speech recogniser did not write
at all (5) are not counted.

## Does masking change what an LLM answers?

Each text went to a local LLM twice, plain and masked, with the same question. Temperature 0. No LLM was
used as a judge; every score is computed. 60 development texts for the first three tasks and 40 letters
written for the fourth, each with a second person in it. In 10 letters nobody can tell who wrote them.

| gemma3:12b | plain | with trpii | difference |
|---|---|---|---|
| finds the topic | 0.667 | 0.717 | +0.050 [-0.017, +0.133] |
| extracts names and numbers | 0.953 | 1.000 | **+0.047** [+0.018, +0.079] |
| keeps them when rewriting | 0.968 | 0.983 | +0.015 [-0.024, +0.062] |
| greets the writer by name (30 letters) | 0.900 | 0.933 | +0.033 [-0.100, +0.167] |
| greets somebody else ↓ | 0.200 | 0.125 | -0.075 [-0.175, +0.025] |
| invents a number or date ↓ | 0.017 | 0.000 | -0.017 [-0.050, +0.000] |
| placeholder left in the rewritten text ↓ | 0.000 | 0.017 | +0.017 [+0.000, +0.050] |

| gemma3:4b | plain | with trpii | difference |
|---|---|---|---|
| finds the topic | 0.550 | 0.550 | +0.000 [-0.117, +0.100] |
| extracts names and numbers | 0.784 | 0.885 | **+0.101** [+0.008, +0.195] |
| keeps them when rewriting | 0.949 | 0.994 | **+0.045** [+0.004, +0.101] |
| greets the writer by name (30 letters) | 0.933 | 0.600 | **-0.333** [-0.533, -0.167] |
| greets somebody else ↓ | 0.275 | 0.525 | **+0.250** [+0.100, +0.400] |
| invents a number or date ↓ | 0.067 | 0.000 | **-0.067** [-0.133, -0.017] |
| placeholder left in the rewritten text ↓ | 0.000 | 0.050 | +0.050 [+0.000, +0.100] |

How the letters were used:

- In the first run the 4B model greeted `[KISI_1]` in 40 of 40 letters, whoever had written them. Seven
  wordings of the instructions were tried on those letters. The one that was kept also says who wrote
  the text. The table comes from 40 **new** letters.
- Two things were corrected **after** the table was first computed, and it was computed again from the same
  answers. trpii did not restore `[KISI_1_AD]` for somebody known by one name only (12B: placeholders left
  0.083 → 0.017). And the score had counted a name that was only mentioned as a greeting ("greets
  somebody else", 12B, went from 0.300 / 0.250 to 0.200 / 0.125).

Two models of one family were tried. Others may behave differently.

## Other checks, on development data

**Other ways of writing**, published model ([table](../data/robustness.md)). Values fully masked: unchanged 0.997, all lower case 0.992, ALL
CAPITALS 0.992, without Turkish letters 0.992, both 0.984, no punctuation 0.995, spelling mistakes 0.997,
unusual separators in numbers 0.995, emoji 1.000, invisible characters 0.997. Spelling mistakes cause the
most needless masks: 5.6 in 1000 words, against 1.9.

**Names of different origin.** Seven groups of 24 names each in the same sentences. Against common Turkish
names the others lose at most 0.011 (names from Arab countries), Kurdish names 0.003. The sentences were
easy, so this shows that no group is left behind there, not that hard sentences are equally safe.

**Numbers split over messages.** 14 conversations written after the rules: 12 fully hidden. 10 other
split numbers: none masked by mistake.

**Speed** on a laptop (i7-9750H, GTX 1650), 1 KB of text: rules 1 ms, GPU 34 ms, processor 165–183 ms. INT8
is smaller, not faster: 112 MB instead of 442 MB. Measured with an earlier model of the same size.

## Limits of these tests

- All texts are invented, most of them sentences by an LLM filled in by code. Real messages will be harder.
- One person checked the labels. There is no second annotator and no agreement score.
- The speech is synthetic: one voice at three pitches. Real calls have noise, accents and people talking at
  the same time.
