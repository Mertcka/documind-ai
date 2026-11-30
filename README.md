# DocuMind AI

**Documents, understood.** A local-first PDF question-answering workspace that combines transparent document retrieval with optional local language-model synthesis.

DocuMind is a portfolio project demonstrating document processing, information retrieval, API design, and a responsive frontend. It is not a production document-management platform.

## Features

- Upload text-based PDFs (up to 12 MB and 150 pages).
- Ask questions and retrieve relevant passages with one-based PDF page references.
- Explore a fictional sample document without uploading anything.
- Run deterministic evidence search without a model, API key, or internet connection after installation.
- Optionally generate answers with a local Ollama model using retrieved passages.
- Remove documents from temporary, server-side memory.
- Use the built-in interactive API documentation at `/docs`.

## Architecture

```mermaid
flowchart LR
    A[PDF upload] --> B[Page extraction]
    B --> C[Overlapping text chunks]
    C --> D[BM25 document index]
    Q[User question] --> D
    D --> E[Ranked passages and page numbers]
    E --> F[Extractive evidence answer]
    E --> G[Optional local Ollama model]
    F --> H[Answer and sources]
    G --> H
```

The retrieval engine implements BM25 in Python. Chunks contain up to 160 words with 32 words of overlap and retain their original PDF page number. Questions are ranked against the chunks, then the evidence engine selects matching sentences. If the optional model is configured, the same ranked excerpts provide context for generation (retrieval-augmented generation, or RAG).

## Technology

| Layer | Technology |
|---|---|
| Backend / REST API | Python 3.12, FastAPI, Pydantic |
| PDF processing | pypdf |
| Retrieval | Custom BM25 index |
| Optional generation | Ollama local chat API |
| Frontend | HTML, CSS, JavaScript |
| Testing | unittest, FastAPI TestClient |
| CI | GitHub Actions |

## Getting started

Clone the repository or extract the source archive. Open a terminal in the project directory.

```bash
git clone https://github.com/Mertcka/documind-ai.git
cd documind-ai
```

On Windows with Python 3.12 installed, you can also run `start-windows.bat` to install dependencies and start the server automatically.

```bash
python -m venv .venv
```

Activate the environment:

- Windows PowerShell: `.venv\Scripts\Activate.ps1`
- macOS / Linux: `source .venv/bin/activate`

```bash
python -m pip install -r requirements.txt
python -m uvicorn documind.main:app --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000**. Select **Try a sample document** or upload a PDF. Example questions for the sample:

- What is the project budget?
- When does the pilot begin?
- What is the technical architecture?

## Optional local AI

The default engine does not need an LLM. To enable synthesis, install [Ollama](https://ollama.com/) and download a suitable local chat model, such as `llama3.2`. The model must be installed and the Ollama server must be running on its default loopback port (11434).

Windows PowerShell:

```powershell
$env:DOCUMIND_MODEL = "llama3.2"
python -m uvicorn documind.main:app --host 127.0.0.1 --port 8000
```

macOS / Linux:

```bash
DOCUMIND_MODEL=llama3.2 python -m uvicorn documind.main:app --host 127.0.0.1 --port 8000
```

Select **Local AI** in the interface. The model receives the question and retrieved excerpts through Ollama's local [chat API](https://docs.ollama.com/api/chat). If generation fails, the application returns evidence excerpts instead. Model output may still contain hallucinations or incorrect citations; always inspect the returned passages. The retrieval core works without a model.

## API

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /api/status | Engine configuration |
| POST | /api/documents?filename=example.pdf | Upload raw PDF bytes |
| POST | /api/demo | Load a fictional project brief |
| POST | /api/ask | Ask a question about a document |
| DELETE | /api/documents/{id} | Remove temporary document |

Example request to `POST /api/ask`:

```json
{
  "document_id": "<ID from the upload response>",
  "question": "What is the project budget?",
  "mode": "evidence"
}
```

## Testing

```bash
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
```

Tests cover PDF extraction, API behavior, retrieval ranking, page references, document removal, invalid files, the sample document and graceful fallback when the optional model is unavailable. Live model output is not automatically tested.

## Privacy and limitations

- Intended for single-user local use. No login, authorization or production isolation is implemented. Keep the server bound to `127.0.0.1`.
- Extracted text and indexes stay in process memory; documents are evicted after one hour on subsequent document operations, or on removal or server restart.
- PDF uploads are not saved to disk by the application. Optional synthesis sends only retrieved text and the question to the configured local Ollama service.
- Scanned/image-only and password-protected PDFs are not supported. OCR and semantic embeddings are possible future improvements.
- Basic lexical matching is not semantic understanding; paraphrases or different languages may produce weak results. Questions are independent, not multi-turn model context.
- This is an educational prototype, not a hardened service for untrusted public uploads.

## Project structure

```text
documind/        API, PDF extraction, retrieval, optional LLM
static/          Responsive browser interface
tests/           Automated retrieval and API tests
.github/         Continuous integration workflow
```

## Author

Mert Cakar · Computer Science / Artificial Intelligence

[GitHub](https://github.com/Mertcka)
