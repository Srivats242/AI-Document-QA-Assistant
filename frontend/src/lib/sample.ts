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
type Page = { page_number: number; text: string };
type Passage = Page & { filename: string; document_id: string };
type Reader = (data: ArrayBuffer, progress: (msg: string) => void, force: boolean) =>
  Promise<{pages: Page[]; scans: number}>;
declare global { interface Window { readPrivatePDF?: Reader } }

const base = "/AI-Document-QA-Assistant/demo/";
export const library = [sampleRecord];
let entries: Passage[] = passages.map(p => ({ ...p, filename, document_id }));
let version = 0;
let worker: Worker | undefined;
let counter = 0;

export function removePDF(id: string) {
  const index = library.findIndex(d => d.document_id === id);
  if (index < 0) return;
  library.splice(index, 1);
  entries = entries.filter(p => p.document_id !== id);
  version++;
}

export async function indexPDF(file: File, progress: (msg: string) => void, force: boolean) {
  const data = await file.arrayBuffer();
  const hash = await crypto.subtle.digest("SHA-256", data);
  const id = Array.from(new Uint8Array(hash), n => n.toString(16).padStart(2, "0")).join("");
  if (library.some(d => d.document_id === id)) return { document_id: id, duplicate: true, scans: 0 };
  if (!window.readPrivatePDF) {
    await new Promise<void>((resolve, reject) => {
      const script = document.createElement("script");
      script.type = "module";
      script.src = base + "read-pdf.mjs";
      script.onload = () => resolve();
      script.onerror = () => reject(new Error("PDF reader failed to load. Try a current browser."));
      document.head.append(script);
    });
  }
  if (!window.readPrivatePDF) throw new Error("PDF reader unavailable. Try the latest Chrome or Edge.");
  const {pages, scans} = await window.readPrivatePDF(data, progress, force);
  if (!pages.length) throw new Error("No readable text found. Try a clearer scan.");
  const chunks: Passage[] = [];
  for (const page of pages) {
    const words = page.text.split(/\s+/);
    for (let i = 0; i < words.length; i += 75) {
      chunks.push({ document_id: id, filename: file.name, page_number: page.page_number,
        text: words.slice(i, i + 90).join(" ") });
      if (i + 90 >= words.length) break;
    }
  }
  if (entries.filter(p => p.document_id !== document_id).length + chunks.length > 300)
    throw new Error("This tab can hold 300 passages. Remove a PDF or use a smaller file.");
  removePDF(document_id);
  entries.push(...chunks);
  library.push({document_id: id, filename: file.name, indexed_pages: pages.length, total_chunks: chunks.length});
  version++;
  return {document_id: id, scans};
}

function run(input: {query: string; context?: string}, signal?: AbortSignal) {
  signal?.throwIfAborted();
  if (!entries.length) throw new Error("Choose a PDF first.");
  const id = ++counter;
  const revision = version;
  const thread = worker ??= new Worker(base + "semantic.mjs", { type: "module" });
  return new Promise<{scores: number[]; answer: string}>((resolve, reject) => {
    const timer = setTimeout(fail, 300000);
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
      reject(new Error("Model unavailable. Check your connection and memory, then retry in a current browser."));
    }
    function cancel() {
      cleanup();
      reject(new DOMException("Cancelled", "AbortError"));
    }
    function receive(event: MessageEvent) {
      if (event.data.id !== id) return;
      if (event.data.error) return fail();
      cleanup();
      if (revision !== version) return reject(new Error("Library changed. Please try again."));
      resolve(event.data);
    }
    thread.addEventListener("message", receive);
    thread.addEventListener("error", fail);
    signal?.addEventListener("abort", cancel);
    thread.postMessage({ id, ...input, revision, passages: entries.map(p => p.text) });
  });
}

export async function sampleSearch(question: string, limit: number, signal?: AbortSignal): Promise<SearchResponse> {
  const {scores} = await run({query: question}, signal);
  const matches = entries.map((entry, i) => ({
    ...entry, distance: 1 - scores[i], relevance_score: scores[i],
  })).sort((a, b) => a.distance - b.distance).slice(0, limit);
  return { matches, total_matches: matches.length, question };
}

export async function sampleAnswer(question: string, signal?: AbortSignal): Promise<AskResponse> {
  if (question.length > 400) throw new Error("Use a question of 400 characters or fewer.");
  const {matches} = await sampleSearch(question, 2, signal);
  const sources = matches.filter((m,i) => m.relevance_score >= 0.28 &&
    (i === 0 || m.relevance_score >= matches[0].relevance_score - 0.06))
    .map((m,i) => ({...m, citation: "[" + (i+1) + "]"}));
  let answer = "I couldn't find enough relevant evidence. Try a more specific question.";
  if (sources.length) {
    const context = sources.map(s => s.text.slice(0,600)).join(" ");
    const generated = await run({query:question, context}, signal);
    answer = (generated.answer || "No answer generated. Review the source below.") +
      " " + sources.map(s => s.citation).join(" ");
  }
  return { answer, question, sources, total_sources: sources.length };
}
