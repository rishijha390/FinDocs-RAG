import chromadb
from pathlib import Path

DOCS_DIR = Path("docs")
DB_DIR = "chroma_db"
COLLECTION = "findocs"
CHUNK_SIZE = 500   # characters per chunk
OVERLAP = 100      # characters repeated between neighbouring chunks


def chunk_text(text, size=CHUNK_SIZE, overlap=OVERLAP):
    chunks, start = [], 0
    while start < len(text):
        chunks.append(text[start:start + size])
        start += size - overlap
    return chunks


def main():
    client = chromadb.PersistentClient(path=DB_DIR)
    try:
        client.delete_collection(COLLECTION)  # start fresh on every run
    except Exception:
        pass
    collection = client.create_collection(COLLECTION)

    files = sorted(DOCS_DIR.glob("*.md"))
    ids, docs, metas = [], [], []
    for path in files:
        text = path.read_text(encoding="utf-8")
        for i, chunk in enumerate(chunk_text(text)):
            ids.append(f"{path.stem}-{i}")
            docs.append(chunk)
            metas.append({"source": path.name, "chunk": i})

    collection.add(ids=ids, documents=docs, metadatas=metas)
    print(f"Indexed {len(ids)} chunks from {len(files)} documents into '{DB_DIR}'")


if __name__ == "__main__":
    main()