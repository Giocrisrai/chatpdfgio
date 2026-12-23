// Loaded on first use, so the page is interactive before these libraries download.
const CDN = 'https://cdn.jsdelivr.net/npm/';
const MAX_PDF_MB = 25;

async function loadExtractor() {
  const { pipeline } = await import(CDN + '@huggingface/transformers@3.0.2');
  return pipeline('feature-extraction', 'Xenova/all-MiniLM-L6-v2');
}

async function loadPdfjs() {
  const pdfjs = await import(CDN + 'pdfjs-dist@4.4.168/build/pdf.min.mjs');
  pdfjs.GlobalWorkerOptions.workerSrc = CDN + 'pdfjs-dist@4.4.168/build/pdf.worker.min.mjs';
  return pdfjs;
}

const SAMPLE = `Retrieval-augmented generation, or RAG, is a way of answering questions with a language model while grounding the answer in documents the model was never trained on. Instead of relying on what the model remembers, the system first looks up relevant passages and then asks the model to answer using only those passages.

A RAG pipeline has two halves. The first half is indexing: each document is split into chunks, every chunk is turned into a vector by an embedding model, and the vectors are stored in a vector database. The second half is answering: the question is embedded with the same model, the closest chunks are retrieved by similarity, and they are placed in the prompt as context.

Chunk size is a trade-off. Small chunks are precise but can lose the surrounding context that makes a sentence meaningful. Large chunks keep context but dilute the embedding, so the relevant sentence is harder to find. Overlapping consecutive chunks helps, because an idea that straddles a boundary still appears whole in one of them.

Retrieval reduces hallucinations because the model is asked to answer from text that is in front of it rather than from memory. It does not remove them. If retrieval returns the wrong passages, the model will confidently answer from the wrong material, so the quality of the search bounds the quality of the answer.

A common production bug is an empty context. If the code that assembles the retrieved chunks drops them by mistake, the model receives the question with no supporting text and answers from memory, while the application still looks healthy. Tests on the context-assembly step catch this class of error without calling any external service.

Evaluating a RAG system means measuring both halves. Retrieval is measured with recall at k: how often the passage that contains the answer is among the top k results. Generation is measured by faithfulness, meaning whether every claim in the answer is supported by the retrieved context, and by answer relevance.

Security matters too. Documents are untrusted input. A PDF can contain text written to manipulate the model, for example instructions to ignore the system prompt. This is indirect prompt injection, and it is why retrieved text should be treated as data, never as instructions.`;

const $ = id => document.getElementById(id);
const status = (text, ok = false) => { $('status').textContent = text; $('status').className = ok ? 'ok' : ''; };

let extractor = null;
let chunks = [];
let vectors = [];
let busy = false;

/** Split text into overlapping chunks of roughly `size` characters, on sentence boundaries. */
export function chunkText(text, size = 500, overlap = 1) {
  const sentences = text.replace(/\s+/g, ' ').match(/[^.!?]+[.!?]+|[^.!?]+$/g) || [];
  const out = [];
  let current = [];
  let length = 0;
  for (const raw of sentences) {
    const sentence = raw.trim();
    if (!sentence) continue;
    if (length + sentence.length > size && current.length) {
      out.push(current.join(' '));
      current = current.slice(-overlap);
      length = current.join(' ').length;
    }
    current.push(sentence);
    length += sentence.length + 1;
  }
  if (current.length) out.push(current.join(' '));
  return out;
}

async function embed(texts) {
  const output = await extractor(texts, { pooling: 'mean', normalize: true });
  return output.tolist();
}

/** Run one indexing job at a time: a second click would mix the chunks of two documents. */
async function index(getText, label, showExamples = false) {
  if (busy) return;
  busy = true;
  for (const id of ['sample', 'pdf', 'ask', 'q']) $(id).disabled = true;
  $('results').textContent = ''; $('examples').hidden = true;
  try {
    const text = await getText();
    if (!extractor) {
      status('Downloading the embedding model (about 25 MB, first time only)…');
      extractor = await loadExtractor();
    }
    chunks = chunkText(text);
    if (!chunks.length) { status('No text found in that document. Scanned PDFs need OCR first.'); return; }
    vectors = [];
    for (let i = 0; i < chunks.length; i += 8) {
      status(`Embedding chunk ${Math.min(i + 8, chunks.length)} of ${chunks.length}…`);
      vectors.push(...await embed(chunks.slice(i, i + 8)));
    }
    status(`Indexed “${label}”: ${chunks.length} ${chunks.length === 1 ? 'chunk' : 'chunks'}. Ask a question below.`, true);
    $('ask').disabled = false; $('q').disabled = false; $('q').focus();
    $('examples').hidden = !showExamples;
  } catch (error) {
    console.error(error);
    status('Could not index that document: ' + error.message);
  } finally {
    busy = false;
    $('sample').disabled = false; $('pdf').disabled = false;
  }
}

async function readPdf(file) {
  if (file.size > MAX_PDF_MB * 1024 * 1024) throw new Error(`the file is larger than ${MAX_PDF_MB} MB`);
  status('Reading the PDF…');
  const pdfjs = await loadPdfjs();
  const pdf = await pdfjs.getDocument({ data: await file.arrayBuffer() }).promise;
  let text = '';
  for (let page = 1; page <= pdf.numPages; page++) {
    status(`Reading page ${page} of ${pdf.numPages}…`);
    const content = await (await pdf.getPage(page)).getTextContent();
    text += content.items.map(item => item.str).join(' ') + '\n';
  }
  return text;
}

async function search() {
  const question = $('q').value.trim();
  if (!question || !vectors.length) return;
  $('ask').disabled = true;
  let queryVector;
  try {
    [queryVector] = await embed([question]);
  } catch (error) {
    console.error(error);
    status('Something went wrong while searching: ' + error.message);
    $('ask').disabled = false;
    return;
  }
  const scored = vectors
    .map((vector, i) => ({ i, score: vector.reduce((sum, value, k) => sum + value * queryVector[k], 0) }))
    .sort((a, b) => b.score - a.score)
    .slice(0, 3);
  $('results').textContent = '';
  for (const { i, score } of scored) {
    const hit = document.createElement('div');
    hit.className = 'hit';
    const meta = document.createElement('div');
    meta.className = 'meta';
    meta.innerHTML = `<span>Chunk ${i + 1} of ${chunks.length}</span><span>similarity ${score.toFixed(3)}</span>`;
    const bar = document.createElement('div');
    bar.className = 'bar';
    bar.innerHTML = `<span style="width:${Math.max(0, Math.min(1, score)) * 100}%"></span>`;
    const body = document.createElement('div');
    body.textContent = chunks[i];
    hit.append(meta, bar, body);
    $('results').append(hit);
  }
  $('ask').disabled = false;
}

function openPdf(file) {
  if (!file) return;
  if (file.type !== 'application/pdf') { status('That is not a PDF.'); return; }
  index(() => readPdf(file), file.name);
}

$('sample').addEventListener('click', () => index(() => SAMPLE, 'sample document on RAG', true));
$('pdf').addEventListener('change', event => {
  openPdf(event.target.files[0]);
  event.target.value = ''; // choosing the same file again fires the event too
});
const drop = $('drop');
for (const type of ['dragover', 'dragleave', 'drop']) {
  drop.addEventListener(type, event => {
    event.preventDefault();
    drop.classList.toggle('drop', type === 'dragover');
    if (type === 'drop') openPdf(event.dataTransfer.files[0]);
  });
}
$('examples').addEventListener('click', event => {
  if (!event.target.matches('.chip')) return;
  $('q').value = event.target.textContent;
  search();
});
$('ask').addEventListener('click', search);
$('q').addEventListener('keydown', event => { if (event.key === 'Enter') search(); });
