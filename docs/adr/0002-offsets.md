# ADR 0002 — Offset standard

**Status:** accepted · 2026-12-08

All public offsets are Python character indices into the ORIGINAL input text, so
`text[span.start:span.end]` always works. Tokenizer and normalization offsets are mapped
back in one place (`trpii.normalize`). Masking is always applied to the original text.
