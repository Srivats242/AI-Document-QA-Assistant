"""Build the public sample from pinned, hash-checked files. Run after next build."""
import argparse
import hashlib
import io
from pathlib import Path
import tarfile
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
MODEL = "https://huggingface.co/Xenova/all-MiniLM-L6-v2/resolve/751bff37182d3f1213fa05d7196b954e230abad9/"
RUNTIME = "https://registry.npmjs.org/@huggingface/transformers/-/transformers-3.8.1.tgz"
FILES = {
    "config.json": "7135149F7CFFA1A573466C6E4D8423ED73B62FD2332C575BF738A0D033F70DF7",
    "special_tokens_map.json": "B6D346BE366A7D1D48332DBC9FDF3BF8960B5D879522B7799DDBA59E76237EE3",
    "tokenizer.json": "DA0E79933B9ED51798A3AE27893D3C5FA4A201126CEF75586296DF9B4D2C62A0",
    "tokenizer_config.json": "9261E7D79B44C8195C1CADA2B453E55B00AEB81E907A6664974B4D7776172AB3",
    "onnx/model_quantized.onnx": "AFDB6F1A0E45B715D0BB9B11772F032C399BABD23BFC31FED1C170AFC848BDB1",
}


def download(url, digest, local):
    if local:
        data = (local / url.split("/")[-1]).read_bytes()
    else:
        with urlopen(url, timeout=120) as response:
            data = response.read(32 * 1024 * 1024)
    if hashlib.sha256(data).hexdigest().upper() != digest:
        raise ValueError("Unexpected asset checksum for " + url)
    return data


def build(local):
    target = ROOT / "frontend/out/demo"
    if not (target.parent / "index.html").is_file():
        raise SystemExit("Build the static frontend first.")
    (target / "minilm/onnx").mkdir(parents=True, exist_ok=True)
    runtime = download(RUNTIME, "207714C36765B87ACCFD9B7B0672C3505805AF97140990E0D9F8AC6E3CD5471E", local)
    with tarfile.open(fileobj=io.BytesIO(runtime), mode="r:gz") as bundle:
        for name in ("LICENSE", "dist/transformers.min.js", "dist/ort-wasm-simd-threaded.jsep.wasm",
                     "dist/ort-wasm-simd-threaded.jsep.mjs"):
            stream = bundle.extractfile("package/" + name)
            (target / Path(name).name).write_bytes(stream.read())
    for name, digest in FILES.items():
        (target / "minilm" / name).write_bytes(download(MODEL + name, digest, local))
    (target / "NOTICE.txt").write_text(
        "MiniLM model: sentence-transformers/all-MiniLM-L6-v2, ONNX conversion by Xenova "
        "(Apache-2.0). Transformers.js by Hugging Face (Apache-2.0). See LICENSE.\n"
        "ONNX Runtime is provided under the MIT license, Copyright Microsoft Corporation.\n"
        "https://github.com/microsoft/onnxruntime/blob/main/LICENSE\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", type=Path, help="Directory of cached files for offline builds")
    build(parser.parse_args().local)

