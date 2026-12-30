// Runs on a worker thread. All weights, tokenizers and runtime files are same-origin.
import { pipeline, env } from "./transformers.min.js";

const base = new URL("./", import.meta.url).href;
env.allowLocalModels = true;
env.allowRemoteModels = false;
env.localModelPath = base;
env.backends.onnx.wasm.wasmPaths = base;
env.backends.onnx.wasm.numThreads = 1;
env.backends.onnx.wasm.proxy = false;

let encoder;
let vectors;
self.onmessage = async ({ data: { id, query, passages } }) => {
  try {
    encoder ??= pipeline("feature-extraction", "minilm", { dtype: "q8", device: "wasm" });
    const encode = await encoder;
    const options = { pooling: "mean", normalize: true };
    vectors ??= (await encode(passages, options)).tolist();
    const [question] = (await encode(query, options)).tolist();
    const scores = vectors.map(row => row.reduce((sum, n, i) => sum + n * question[i], 0));
    self.postMessage({ id, scores });
  } catch (error) {
    console.error("MiniLM startup failed", error);
    self.postMessage({ id, error: true });
  }
};

