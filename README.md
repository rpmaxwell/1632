# 1632

A RAG pipeline for grounding LLM prose generation in the *1632* book series (Ring of Fire) — chunking and embedding the novels alongside technical and historical reference material (e.g. period saltpeter/gunpowder production), so generated scenes can be checked against and draw on that grounding.

**Stack:** Python, LanceDB (vector store), ebooklib/pypdf for source extraction.
**Status:** experimental.

## What's not in this repo

`corpus/` — the source novels (`.epub`), reference PDFs, extracted chapter text, and the LanceDB index built from them — is entirely `.gitignore`'d. It's copyrighted third-party material; this repo only contains the pipeline that processes it, not the content itself.

## Run locally

Requires your own copies of the source texts placed in `corpus/`.

```bash
uv sync
uv run python preprocess.py   # extract + chunk sources into corpus/chapters/
uv run python chunk.py        # build the LanceDB index
```
