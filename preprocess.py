"""
Multi-source preprocessor. Run this whenever you add a new source to corpus/.

Outputs:
  corpus/chapters/1632/           - 00_prologue.md, 01_chapter_01.md ...
  corpus/chapters/1633/           - 01_chapter_01.md ...
  corpus/chapters/ring_of_fire/   - 01_in_the_navy.md ... (stories as chapters)
  corpus/chapters/thesis_saltpeter/ - 01_kapitel_1.md ...
  corpus/reference/               - afterword.md, rof_preface.md

Skips: AmbixSaltpetre.pdf (scanned image, no extractable text)
Note:  thesis_23064.pdf is in German; queries in English will work but less sharply.
"""
import re
import unicodedata
from pathlib import Path

import ebooklib
from ebooklib import epub
from bs4 import BeautifulSoup
import html2text
import pypdf

CORPUS = Path("corpus")


def _html2md(item) -> str:
    h = html2text.HTML2Text()
    h.body_width = 0
    h.ignore_images = True
    soup = BeautifulSoup(item.get_content(), "html.parser")
    return h.handle(str(soup)).strip()


def _slugify(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^\w]+", "_", text.lower()).strip("_")


# ── 1632 ──────────────────────────────────────────────────────────────────────

def process_1632():
    out = CORPUS / "chapters" / "1632"
    out.mkdir(parents=True, exist_ok=True)

    CHAPTER_RE = re.compile(r'^\*\*(Chapter (\d+))\*\*\s*$', re.MULTILINE)
    PROLOGUE_RE = re.compile(r'^\*\*Prologue\*\*\s*$', re.MULTILINE)
    AFTERWORD_RE = re.compile(r'^\*\*Author', re.MULTILINE)

    def normalize(md):
        md = re.sub(r'^\*\*(Chapter \d+)\*\*\s*$', r'## \1', md, flags=re.MULTILINE)
        md = re.sub(r'^\*\*Prologue\*\*\s*$', r'## Prologue', md, flags=re.MULTILINE)
        md = re.sub(r"^\*\*Author's Afterword\*\*\s*$", r"## Author's Afterword", md, flags=re.MULTILINE)
        return md

    book = epub.read_epub(str(CORPUS / "1632.epub"))
    saved = skipped = 0
    for item in book.get_items_of_type(ebooklib.ITEM_DOCUMENT):
        md = _html2md(item)
        if not md:
            skipped += 1; continue

        if m := CHAPTER_RE.search(md):
            n = int(m.group(2))
            (out / f"{n:02d}_chapter_{n:02d}.md").write_text(normalize(md))
            saved += 1
        elif PROLOGUE_RE.search(md):
            (out / "00_prologue.md").write_text(normalize(md))
            saved += 1
        elif AFTERWORD_RE.search(md):
            ref = CORPUS / "reference"
            ref.mkdir(exist_ok=True)
            (ref / "afterword.md").write_text(normalize(md))
            saved += 1
        else:
            skipped += 1

    print(f"  1632: {saved} files → chapters/1632/, {skipped} skipped")


# ── 1633 ──────────────────────────────────────────────────────────────────────

def process_1633():
    out = CORPUS / "chapters" / "1633"
    out.mkdir(parents=True, exist_ok=True)

    # Headings vary between # and ## with bold: "#  **Chapter N**"
    CHAPTER_RE = re.compile(r'^#{1,3}\s+\*\*(Chapter (\d+))\*\*\s*$', re.MULTILINE)

    def normalize(md):
        md = re.sub(r'^#{1,3}\s+\*\*(Chapter \d+)\*\*\s*$', r'## \1', md, flags=re.MULTILINE)
        return md

    book = epub.read_epub(str(CORPUS / "1633.epub"))
    saved = skipped = 0
    for item in book.get_items_of_type(ebooklib.ITEM_DOCUMENT):
        md = _html2md(item)
        if not md:
            skipped += 1; continue

        if m := CHAPTER_RE.search(md):
            n = int(m.group(2))
            (out / f"{n:02d}_chapter_{n:02d}.md").write_text(normalize(md))
            saved += 1
        else:
            skipped += 1

    print(f"  1633: {saved} files → chapters/1633/, {skipped} skipped")


# ── Ring of Fire ───────────────────────────────────────────────────────────────

def process_ring_of_fire():
    out = CORPUS / "chapters" / "ring_of_fire"
    out.mkdir(parents=True, exist_ok=True)
    ref = CORPUS / "reference"
    ref.mkdir(exist_ok=True)

    STORY_RE = re.compile(r'^#\s+\*\*(.+?)\*\*\s*$', re.MULTILINE)
    AUTHOR_RE = re.compile(r'^###\s+\*\*(.+?)\*\*\s*$', re.MULTILINE)

    # Titles that are front matter, not stories
    SKIP_TITLES = {"Ring of Fire", "Also in this series:"}

    def normalize(md):
        # # **Title** → ## Title
        md = re.sub(r'^#\s+\*\*(.+?)\*\*\s*$', r'## \1', md, flags=re.MULTILINE)
        # ### **Author** subheadings → strip (author in metadata via filename)
        md = re.sub(r'^###\s+\*\*.+?\*\*\s*$', '', md, flags=re.MULTILINE)
        # Internal chapter markers (Wallenstein Gambit) → strip
        md = re.sub(r'^###\s+\*\*Chapter.+\*\*.*$', '', md, flags=re.MULTILINE)
        return md.strip()

    book = epub.read_epub(str(CORPUS / "Ring_of_Fire.epub"))
    story_idx = 0
    saved = skipped = 0

    for item in book.get_items_of_type(ebooklib.ITEM_DOCUMENT):
        md = _html2md(item)
        if not md:
            skipped += 1; continue

        m_story = STORY_RE.search(md)
        if not m_story:
            skipped += 1; continue

        title = m_story.group(1)

        if title in SKIP_TITLES:
            skipped += 1; continue

        if title == "Preface":
            (ref / "rof_preface.md").write_text(normalize(md))
            saved += 1; continue

        story_idx += 1
        slug = _slugify(title)
        (out / f"{story_idx:02d}_{slug}.md").write_text(normalize(md))
        saved += 1

    print(f"  Ring of Fire: {saved} files → chapters/ring_of_fire/, {skipped} skipped")


# ── Thesis (German) ────────────────────────────────────────────────────────────

def process_thesis():
    out = CORPUS / "chapters" / "thesis_saltpeter"
    out.mkdir(parents=True, exist_ok=True)

    reader = pypdf.PdfReader(str(CORPUS / "thesis_23064.pdf"))
    KAPITEL_RE = re.compile(r'^KAPITEL\s+(\w+)', re.MULTILINE)

    # Group pages by chapter (KAPITEL heading marks a new section)
    sections: list[tuple[str, list[str]]] = []
    current_title = "front_matter"
    current_pages: list[str] = []

    for page in reader.pages:
        text = (page.extract_text() or "").strip()
        if not text:
            continue
        m = KAPITEL_RE.match(text)
        if m:
            if current_pages:
                sections.append((current_title, current_pages))
            current_title = f"kapitel_{m.group(1).lower()}"
            current_pages = [text]
        else:
            current_pages.append(text)

    if current_pages:
        sections.append((current_title, current_pages))

    saved = 0
    for idx, (title, pages) in enumerate(sections):
        if title == "front_matter":
            continue
        content = f"## {title.replace('_', ' ').title()}\n\n" + "\n\n".join(pages)
        (out / f"{idx:02d}_{title}.md").write_text(content)
        saved += 1

    print(f"  thesis_23064 (DE): {saved} sections → chapters/thesis_saltpeter/")


# ── Ambix journal article (OCR'd) ─────────────────────────────────────────────

def process_ambix():
    out = CORPUS / "chapters" / "ambix_saltpetre"
    out.mkdir(parents=True, exist_ok=True)

    reader = pypdf.PdfReader(str(CORPUS / "AmbixSaltpetre_ocr.pdf"))

    # Small article (9 pages) — group into logical sections by detecting
    # all-caps section headers, otherwise concatenate into one document
    SECTION_RE = re.compile(r'^[A-Z][A-Z\s]{8,}$', re.MULTILINE)

    sections: list[tuple[str, list[str]]] = []
    current_title = "introduction"
    current_pages: list[str] = []

    for page in reader.pages:
        text = (page.extract_text() or "").strip()
        if not text:
            continue
        m = SECTION_RE.search(text)
        if m and m.group().strip() not in {"THE PRODUCTION OF SALTPETRE IN THE MIDDLE AGES"}:
            if current_pages:
                sections.append((current_title, current_pages))
            current_title = _slugify(m.group().strip())
            current_pages = [text]
        else:
            current_pages.append(text)

    if current_pages:
        sections.append((current_title, current_pages))

    for idx, (title, pages) in enumerate(sections):
        heading = title.replace("_", " ").title()
        content = f"## {heading}\n\n" + "\n\n".join(pages)
        (out / f"{idx+1:02d}_{title}.md").write_text(content)

    print(f"  AmbixSaltpetre (OCR): {len(sections)} sections → chapters/ambix_saltpetre/")


# ──────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("Preprocessing all sources...")
    process_1632()
    process_1633()
    process_ring_of_fire()
    process_thesis()
    process_ambix()
    print("\nDone. Run chunk.py next.")
