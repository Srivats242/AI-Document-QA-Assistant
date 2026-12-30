import { getDocument, GlobalWorkerOptions } from "./pdf.min.mjs";

const base = new URL("./", import.meta.url).href;
GlobalWorkerOptions.workerSrc = base + "pdf.worker.min.mjs";

async function startOCR() {
  if (!window.Tesseract) {
    await new Promise((resolve, reject) => {
      const script = document.createElement("script");
      script.src = base + "tesseract.min.js";
      script.onload = resolve;
      script.onerror = () => reject(new Error("OCR download failed. Check your connection."));
      document.head.append(script);
    });
  }
  return window.Tesseract.createWorker("eng", 1, {
    workerPath: base + "worker.min.js", corePath: base, langPath: base.slice(0, -1),
    workerBlobURL: false, cacheMethod: "none",
  });
}

window.readPrivatePDF = async (data, progress, forceOCR) => {
  const task = getDocument({
    data, isEvalSupported: false, enableXfa: false, maxImageSize: 25000000,
    cMapUrl: base + "cmaps/", cMapPacked: true,
    wasmUrl: base + "wasm/", standardFontDataUrl: base + "standard_fonts/",
  });
  let ocr;
  const pages = [];
  let scans = 0;
  try {
    const pdf = await task.promise;
    if (pdf.numPages > 30) throw new Error("Choose a PDF with 30 pages or fewer.");
    for (let n = 1; n <= pdf.numPages; n++) {
      progress("Reading page " + n + " of " + pdf.numPages);
      const page = await pdf.getPage(n);
      const content = await page.getTextContent();
      let text = content.items.map(item => item.str || "").join(" ").trim();
      if (forceOCR || text.replace(/\s/g, "").length < 16) {
        progress("Running English OCR on page " + n + " of " + pdf.numPages);
        ocr ??= await startOCR();
        const size = page.getViewport({ scale: 1 });
        const viewport = page.getViewport({ scale: Math.min(3, 2200 / Math.max(size.width, size.height)) });
        const canvas = document.createElement("canvas");
        canvas.width = Math.ceil(viewport.width);
        canvas.height = Math.ceil(viewport.height);
        await page.render({ canvas, viewport }).promise;
        const result = await ocr.recognize(canvas);
        text = result.data.text.trim() || text;
        scans++;
        canvas.width = canvas.height = 0;
      }
      if (text) pages.push({ page_number: n, text: text.replace(/\s+/g, " ") });
      page.cleanup();
    }
    return { pages, scans };
  } catch (error) {
    if (error.name === "PasswordException") throw new Error("Unlock this PDF first, then choose it again.");
    if (error.message.startsWith("Choose a PDF")) throw error;
    throw new Error("Unable to read this PDF. Check your connection and try an unlocked PDF in a current browser.");
  } finally {
    await ocr?.terminate();
    await task.destroy();
  }
};
