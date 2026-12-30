# Changelog

## 0.1.2

Please update if you use the LiteLLM guardrail.

- **Fixed: a value could go to the wrong person.** LiteLLM lets a client choose the call id
  (`x-litellm-call-id`). When two requests with the same id ran at the same time, the answer to one was
  restored with the values of the other. Requests without that header were not affected.
- Fixed: a very long run of number words ("beş yüz otuz iki ..." for many pages) used up the memory. Other long
  texts are faster too.
- A mistyped label (`labels=["PHONE"]`) is now an error. It used to be ignored, and nothing was masked.
  The same for one text instead of a list.
- The guardrail logs a warning when it runs without a model.
- Data card: how the test labels were checked, and four test sentences that are close to training patterns.

What is found and masked is the same as before, and so is the model.

## 0.1.1

- On PyPI: `pip install "trpii[onnx]"`.
- Removed the install option `presidio`; no code used it.

Finding, masking and restoring are the same as in 0.1.0, and so is the model.

## 0.1.0

First release.

- Finds 14 kinds of personal data in Turkish text with rules, a fine-tuned BERTurk and a small dictionary.
- `Session` masks and restores a conversation: one number for each person, fitting suffixes, streamed answers.
- Numbers split over messages, and a mode for speech transcripts.
- Real values are not written into links to unknown sites.
- Command line, local demo page, HTTP service and LiteLLM guardrail.
- Model on Hugging Face, full and INT8: `HaticeB/trpii`.
- Results and limits: [docs/results.md](docs/results.md), [docs/limits.md](docs/limits.md).
