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
let generator;
let version = -1;
let vectors;
let queue = Promise.resolve();

async function processRequest({id, query, passages, revision, context}) {
  try {
    const settings = { dtype: "q8", device: "wasm" };
    if (context) {
      generator ??= await pipeline("text2text-generation", "flan", settings);
      const prompt = "Answer the question using the context.\nContext: " + context + "\nQuestion: " + query + "\nAnswer:";
      const [result] = await generator(prompt, {max_new_tokens: 72, do_sample: false, num_beams: 1});
      self.postMessage({id, answer: result.generated_text.trim()});
      return;
    }
    encoder ??= await pipeline("feature-extraction", "minilm", settings);
    const options = { pooling: "mean", normalize: true };
    if (revision !== version) {
      const rows = [];
      for (let i = 0; i < passages.length; i += 6) {
        rows.push(...(await encoder(passages.slice(i, i+6), options)).tolist());
      }
      vectors = rows;
      version = revision;
    }
    const [question] = (await encoder(query, options)).tolist();
    const scores = vectors.map(row => row.reduce((sum, n, i) => sum + n * question[i], 0));
    self.postMessage({id, scores});
  } catch (error) {
    console.error("Browser inference failed", error);
    self.postMessage({id, error: true});
  }
}

self.onmessage = ({data}) => {
  queue = queue.then(() => processRequest(data));
};
