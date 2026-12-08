# ADR 0001 — Python core

**Status:** accepted · 2026-12-08

Core is pure Python with zero mandatory dependencies. Model inference is an optional extra
(`trpii[model]`, ONNX Runtime). Port hot paths to Rust only if benchmarks show a bottleneck.
