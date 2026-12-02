import re
import chromadb
from pathlib import Path

DOCS_DIR = Path("docs")
DB_DIR = "chroma_db"
COLLECTION = "findocs"

# ---- Phase 4 switches ----
CHUNKING = "section"   # "fixed" or "section"
ADD_TITLE = True       # prefix each section chunk with its title and header (version, date, status)
CHUNK_SIZE = 500       # used only when CHUNKING = "fixed"
OVERLAP = 100


def doc_metadata(text):
    """Read status, audience and access level from the document's header line."""
    lines = text.splitlines()
    header = lines[1] if len(lines) > 1 else ""
    status = "superseded" if "SUPERSEDED" in header.upper() else "current"
    m = re.search(r"Applies to:\s*([^·]+)", header)
    applies_to = m.group(1).strip() if m else "all employees"
    a = re.search(r"Access:\s*([^·]+)", header)
    access = "hr" if a and "hr" in a.group(1).lower() else "all"
    return {"status": status, "applies_to": applies_to, "access": access}


def chunk_fixed(text, size=CHUNK_SIZE, overlap=OVERLAP):
    chunks, start = [], 0
    while start < len(text):
        chunks.append(("", text[start:start + size]))
        start += size - overlap
    return chunks


def chunk_sections(text, add_title=ADD_TITLE):
    """One chunk per '## ' section, so tables and lists are never split."""
    lines = text.splitlines()
    title = lines[0].lstrip("# ").strip()
    header = lines[1].strip() if len(lines) > 1 else ""
    sections, heading, current = [], "Header", [header] if header else []
    for line in lines[2:]:
        if line.startswith("## "):
            if any(l.strip() for l in current):
                sections.append((heading, "\n".join(current).strip()))
            heading, current = line[3:].strip(), [line]
        else:
            current.append(line)
    if any(l.strip() for l in current):
        sections.append((heading, "\n".join(current).strip()))
    if add_title:
        # contextual header: every chunk carries its title, version, date and status
        return [(h, f"{title}\n{header}\n{body}") if h != "Header" else (h, f"{title}\n{body}")
                for h, body in sections]
    return sections


def main():
    client = chromadb.PersistentClient(path=DB_DIR)
    try:
        client.delete_collection(COLLECTION)
    except Exception:
        pass
    collection = client.create_collection(COLLECTION)

    files = sorted(DOCS_DIR.glob("*.md"))
    if not files:
        raise SystemExit(f"No .md files found in '{DOCS_DIR.resolve()}'. Check the docs folder.")

    ids, docs, metas = [], [], []
    counts = {"current": 0, "superseded": 0, "hr_only": 0}
    for path in files:
        text = path.read_text(encoding="utf-8")
        meta = doc_metadata(text)
        counts[meta["status"]] += 1
        counts["hr_only"] += meta["access"] == "hr"
        pieces = chunk_fixed(text) if CHUNKING == "fixed" else chunk_sections(text)
        for i, (section, chunk) in enumerate(pieces):
            ids.append(f"{path.stem}-{i}")
            docs.append(chunk)
            metas.append({"source": path.name, "chunk": i, "section": section, **meta})

    collection.add(ids=ids, documents=docs, metadatas=metas)
    print(f"Indexed {len(ids)} chunks from {len(files)} documents "
          f"({counts['current']} current, {counts['superseded']} superseded, {counts['hr_only']} HR-only; "
          f"chunking={CHUNKING}, add_title={ADD_TITLE})")


if __name__ == "__main__":
    main()
