"""
Scene-aware chunking for fiction RAG. Reads corpus/chapters/*/,
writes corpus/chunks.jsonl and rebuilds corpus/lancedb.

Per chapter file:
  1. Split on scene breaks (\n\n* * *\n\n)
  2. Scenes <= 1000 tokens (~4000 chars) → single chunk
  3. Scenes > 1000 tokens → RecursiveCharacterTextSplitter fallback

Source is derived from the subdirectory name (e.g. "1633", "ring_of_fire").
PDF-sourced files have no scene breaks; they fall straight through to size splitting.

Each chunk record:
  chunk_id     - src:ch01_s00_c00
  source       - "1632" | "1633" | "ring_of_fire" | "thesis_saltpeter"
  chapter      - heading extracted from file
  chapter_num  - sort order within source (from filename prefix)
  scene_index  - 0-based scene within chapter
  chunk_index  - 0-based sub-chunk within scene
  tokens_est   - estimated token count (chars / 4)
  text         - chunk content
"""
import json
import os
import re
from pathlib import Path

import lancedb
from lancedb.index import FTS
from langchain_text_splitters import RecursiveCharacterTextSplitter
from sentence_transformers import SentenceTransformer
from tqdm import tqdm

CHAPTERS_DIR = Path("corpus/chapters")
OUTPUT_PATH = Path("corpus/chunks.jsonl")
DB_PATH = "corpus/lancedb"
TABLE = "chunks_1632"
EMBED_MODEL = "all-MiniLM-L6-v2"
BATCH = 64

SCENE_BREAK = re.compile(r'\n\n\* \* \*\n\n')
HEADING_RE = re.compile(r'^## (.+)$', re.MULTILINE)

MAX_CHARS = 4000
FALLBACK = RecursiveCharacterTextSplitter(
    chunk_size=MAX_CHARS,
    chunk_overlap=400,
    separators=["\n\n", "\n", " "],
)


def chapter_num(path: Path) -> int:
    m = re.match(r'^(\d+)_', path.name)
    return int(m.group(1)) if m else 0


def chapter_title(md: str) -> str:
    m = HEADING_RE.search(md)
    return m.group(1) if m else "Unknown"


def chunk_file(path: Path, source: str) -> list[dict]:
    md = path.read_text()
    title = chapter_title(md)
    ch_num = chapter_num(path)
    scenes = SCENE_BREAK.split(md)

    records = []
    for s_idx, scene in enumerate(scenes):
        scene = scene.strip()
        if not scene:
            continue
        sub = [scene] if len(scene) <= MAX_CHARS else [
            t.strip() for t in FALLBACK.split_text(scene) if t.strip()
        ]
        for c_idx, text in enumerate(sub):
            records.append({
                "chunk_id": f"{source}:ch{ch_num:02d}_s{s_idx:02d}_c{c_idx:02d}",
                "source": source,
                "chapter": title,
                "chapter_num": ch_num,
                "scene_index": s_idx,
                "chunk_index": c_idx,
                "tokens_est": round(len(text) / 4),
                "text": text,
            })
    return records


def main():
    source_dirs = sorted(d for d in CHAPTERS_DIR.iterdir() if d.is_dir())
    if not source_dirs:
        raise SystemExit(f"No subdirectories found in {CHAPTERS_DIR} — run preprocess.py first.")

    all_chunks = []
    for src_dir in source_dirs:
        source = src_dir.name
        files = sorted(src_dir.glob("*.md"))
        src_chunks = []
        for path in files:
            src_chunks.extend(chunk_file(path, source))

        if src_chunks:
            token_counts = [c["tokens_est"] for c in src_chunks]
            print(
                f"  {source}: {len(files)} files → {len(src_chunks)} chunks | "
                f"avg {sum(token_counts)//len(token_counts)} tok | "
                f"max {max(token_counts)} tok"
            )
        all_chunks.extend(src_chunks)

    OUTPUT_PATH.write_text("\n".join(json.dumps(c) for c in all_chunks) + "\n")
    print(f"\n{len(all_chunks)} total chunks → {OUTPUT_PATH}")

    # Re-embed and rebuild LanceDB
    print(f"\nEmbedding with {EMBED_MODEL}...")
    os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
    model = SentenceTransformer(EMBED_MODEL)

    texts = [c["text"] for c in all_chunks]
    vectors = []
    for i in tqdm(range(0, len(texts), BATCH), desc="Embedding"):
        vecs = model.encode(texts[i:i+BATCH], normalize_embeddings=True)
        vectors.extend(vecs.tolist())

    records = [{**c, "vector": v} for c, v in zip(all_chunks, vectors)]

    db = lancedb.connect(DB_PATH)
    tbl = db.create_table(TABLE, records, mode="overwrite")
    tbl.create_index("text", config=FTS())
    print(f"Table '{TABLE}': {tbl.count_rows()} rows, FTS index rebuilt.")


if __name__ == "__main__":
    main()
