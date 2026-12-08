# ADR 0003 — In-memory session vault

**Status:** accepted · 2026-12-08

Token ↔ value mappings live only in the in-process `Session` object for the life of one
conversation. Nothing is persisted by default (data minimisation). A persistent encrypted
vault is out of scope for v0.1.
