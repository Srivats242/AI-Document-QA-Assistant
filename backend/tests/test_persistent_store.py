import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class TestPersistentStore(unittest.TestCase):
    def test_index_survives_process_restart_and_isolation(self):
        """Use real Chroma, but only temporary paths and explicit test vectors."""
        backend = Path(__file__).resolve().parents[1]
        writer = """
from pathlib import Path
import sys
from persistent_store import open_persistent_store
_, collection = open_persistent_store(Path(sys.argv[1]))
collection.upsert(
    ids=["doc_chunk_0"], embeddings=[[1.0, 0.0]],
    documents=["Public sample evidence."],
    metadatas=[{"document_id": "doc", "page_number": 1}],
)
assert collection.count() == 1
"""
        reader = """
from pathlib import Path
import sys
from persistent_store import open_persistent_store
_, collection = open_persistent_store(Path(sys.argv[1]))
assert collection.count() == 1
record = collection.get(ids=["doc_chunk_0"])
assert record["documents"] == ["Public sample evidence."]
assert record["metadatas"][0]["page_number"] == 1
matches = collection.query(query_embeddings=[[1.0, 0.0]], n_results=1)
assert matches["ids"] == [["doc_chunk_0"]]
_, separate = open_persistent_store(Path(sys.argv[2]))
assert separate.count() == 0
"""
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / "mounted" / "chroma"
            separate = Path(directory) / "isolated" / "chroma"
            for code in (writer, reader):
                with self.subTest(phase="write" if code == writer else "reopen"):
                    result = subprocess.run(
                        [sys.executable, "-c", code, str(db), str(separate)],
                        cwd=backend, capture_output=True, text=True, timeout=60,
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)
