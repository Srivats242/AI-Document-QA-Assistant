import { sampleRecord, sampleSearch, sampleAnswer } from "./sample";

export const browserDemo = process.env.NEXT_PUBLIC_SAMPLE_MODE === "true";

const API_BASE_URL = (
  process.env.NEXT_PUBLIC_API_URL?.trim() ||
  "http://127.0.0.1:8000"
).replace(/\/+$/, "");

export async function fetchDemoCapabilities(
  signal?: AbortSignal
): Promise<boolean> {
  if (browserDemo) return true;
  const response = await fetch(`${API_BASE_URL}/capabilities`, { signal });
  if (!response.ok) {
    throw new Error("Unable to check document editing permissions.");
  }
  const result = await response.json();
  if (typeof result.read_only_demo !== "boolean") {
    throw new Error("Invalid document editing permissions.");
  }
  return result.read_only_demo;
}

export type DocumentStats = {
  total_documents: number;
  total_chunks: number;
  total_indexed_pages: number;
};

export type DocumentRecord = {
  document_id: string;
  filename: string;
  total_chunks: number;
  indexed_pages: number;
};

export type DocumentsResponse = {
  count: number;
  documents: DocumentRecord[];
};

export async function fetchDocumentStats(
  signal?: AbortSignal
): Promise<DocumentStats> {
  if (browserDemo) return { total_documents: 1, total_chunks: sampleRecord.total_chunks, total_indexed_pages: 2 };
  const response = await fetch(
    `${API_BASE_URL}/stats`,
    { signal }
  );

  if (!response.ok) {
    throw new Error(
      `Failed to fetch statistics: ${response.status}`
    );
  }

  return response.json();
}

export async function fetchDocuments(
  signal?: AbortSignal
): Promise<DocumentsResponse> {
  if (browserDemo) return { count: 1, documents: [sampleRecord] };
  const response = await fetch(
    `${API_BASE_URL}/documents`,
    { signal }
  );

  if (!response.ok) {
    throw new Error(
      `Failed to fetch documents: ${response.status}`
    );
  }

  return response.json();
}


export async function deleteDocument(
  documentId: string
): Promise<void> {
  const response = await fetch(
    `${API_BASE_URL}/documents/${encodeURIComponent(documentId)}`,
    {
      method: "DELETE",
    }
  );

  if (!response.ok) {
    throw new Error(
      `Failed to delete document: ${response.status}`
    );
  }
}


export type UploadResponse = {
  document_id: string;
  duplicate?: boolean;
};

export async function uploadDocument(
  file: File
): Promise<UploadResponse> {
  const formData = new FormData();
  formData.append("file", file);

  const response = await fetch(
    `${API_BASE_URL}/upload`,
    {
      method: "POST",
      body: formData,
    }
  );

  if (!response.ok) {
    throw new Error(
      `Failed to upload document: ${response.status}`
    );
  }

  return response.json();
}


export type SearchMatch = {
  document_id: string;
  filename: string;
  page_number: number;
  text: string;
  distance: number;
  relevance_score: number;
};

export type SearchResponse = {
  question: string;
  total_matches: number;
  matches: SearchMatch[];
};

export async function searchAllDocuments(
  question: string,
  limit: number = 5
): Promise<SearchResponse> {
  if (browserDemo) return sampleSearch(question, limit);
  const response = await fetch(
    `${API_BASE_URL}/search/all`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        question,
        limit,
      }),
    }
  );

  if (!response.ok) {
    const errorData = await response
      .json()
      .catch(() => null);

    if (response.status === 429) throw new Error("Search limit reached. Try again later.");
    if (response.status === 404) throw new Error("No indexed passages found.");
    throw new Error(
      (typeof errorData?.detail === "string" ? errorData.detail : null) ??
        `Search failed: ${response.status}`
    );
  }

  return response.json();
}


export type AskSource = SearchMatch & {
  citation: string;
};

export type AskResponse = {
  question: string;
  answer: string;
  total_sources: number;
  sources: AskSource[];
};

export async function askQuestion(
  question: string,
  limit: number = 10,
  signal?: AbortSignal
): Promise<AskResponse> {
  if (browserDemo) return sampleAnswer(question, signal);
  const response = await fetch(
    `${API_BASE_URL}/ask`,
    {
      signal: signal ?? AbortSignal.timeout(90000),
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        question,
        limit,
      }),
    }
  );

  if (!response.ok) {
    const errorData = await response
      .json()
      .catch(() => null);

    throw new Error(
      typeof errorData?.detail === "string"
        ? errorData.detail
        : `AI answer generation failed: ${response.status}`
    );
  }

  return response.json();
}

