import type { AskResponse, SearchResponse } from "./api";

const filename = "Fictional_Library_Service_Guide.pdf";
const document_id = "maple-library";
const passages = [
  { page_number: 1, text: "Opening hours: Monday through Friday, 9 AM to 6 PM; Saturday, 10 AM to 4 PM. The library is closed on Sunday." },
  { page_number: 1, text: "Membership is free. Members may borrow up to 8 books for 21 days." },
  { page_number: 1, text: "Books may be renewed once for an additional 14 days if nobody has reserved them." },
  { page_number: 2, text: "The library offers a free digital skills workshop on the first Tuesday of every month. Registration is required and capacity is 20 attendees." },
  { page_number: 2, text: "Two quiet study rooms can be reserved for up to 2 hours per day." },
  { page_number: 2, text: "Printing costs 10 cents per black-and-white page and 25 cents per color page." },
  { page_number: 2, text: "Wi-Fi access is free for visitors." },
];
export const sampleRecord = { document_id, filename, total_chunks: passages.length, indexed_pages: 2 };
let worker: Worker | undefined;
let counter = 0;

function similarities(query: string, signal?: AbortSignal) {
  signal?.throwIfAborted();
  const id = ++counter;
  const thread = worker ??= new Worker("/AI-Document-QA-Assistant/demo/semantic.mjs", { type: "module" });
  return new Promise<number[]>((resolve, reject) => {
    const timer = setTimeout(fail, 120000);
    function cleanup() {
      clearTimeout(timer);
      thread.removeEventListener("message", receive);
      thread.removeEventListener("error", fail);
      signal?.removeEventListener("abort", cancel);
    }
    function fail() {
      cleanup();
      if (worker === thread) worker = undefined;
      thread.terminate();
      reject(new Error("The browser model could not load. Check your connection and retry in a current browser with WebAssembly."));
    }
    function cancel() {
      cleanup();
      reject(new DOMException("Cancelled", "AbortError"));
    }
    function receive(event: MessageEvent) {
      if (event.data.id !== id) return;
      if (event.data.error) return fail();
      cleanup();
      resolve(event.data.scores);
    }
    thread.addEventListener("message", receive);
    thread.addEventListener("error", fail);
    signal?.addEventListener("abort", cancel, { once: true });
    thread.postMessage({ id, query, passages: passages.map(p => p.text) });
  });
}

export async function sampleSearch(question: string, limit: number, signal?: AbortSignal): Promise<SearchResponse> {
  const scores = await similarities(question, signal);
  const matches = passages.map((entry, i) => ({
    ...entry, filename, document_id, distance: 1 - scores[i], relevance_score: scores[i],
  })).sort((a, b) => a.distance - b.distance).slice(0, limit);
  return { matches, total_matches: matches.length, question };
}

export async function sampleAnswer(question: string, signal?: AbortSignal): Promise<AskResponse> {
  const { matches } = await sampleSearch(question, 2, signal);
  const sources = matches.filter((m, i) => m.relevance_score >= 0.32 &&
    (i === 0 || m.relevance_score >= matches[0].relevance_score - 0.07))
    .map((m, i) => ({ ...m, citation: "[" + (i + 1) + "]" }));
  const answer = sources.length
    ? sources.map(s => s.text + " " + s.citation).join("\n\n")
    : "I couldn’t find strong evidence for that question in the Maple Library guide.";
  return { answer, question, sources, total_sources: sources.length };
}

