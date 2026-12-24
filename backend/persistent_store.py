"""Initialize the live Chroma collection without loading embedding models."""

from pathlib import Path


def open_persistent_store(db_path: Path):
    import chromadb

    db_path.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(db_path))
    collection = client.get_or_create_collection(
        name="document_chunks",
        metadata={"hnsw:space": "cosine"},
    )
    return client, collection
