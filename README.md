# AI Study & Document Assistant

A modular Python study assistant that turns text-based PDFs into summaries, interactive quizzes, flashcards, and answers with source pages. Run locally with Ollama or use an OpenAI-compatible cloud API such as OpenAI or Groq.

## Features

- Page-by-page PDF extraction from paths or uploads, whitespace cleanup, and document statistics.
- Overlapping character chunks preserve the entire document and its page references.
- Brief, detailed, and bullet-point summaries use hierarchical synthesis for long PDFs.
- Configurable multiple-choice quizzes (1–50 questions), scoring, and explanations.
- Flashcards (1–50 cards) with reveal and navigation controls.
- Lightweight lexical retrieval for document Q&A with validated source page numbers.
- Markdown summaries, Anki CSV, flashcard JSON, and quiz JSON downloads.
- Session-scoped results persist across Streamlit reruns. Replacing/removing the PDF clears document results.
- Provider adapter supports normal responses, streaming, JSON mode, bounded HTTP timeouts, and readable errors.
- Offline pytest tests mock HTTP and reject accidental network calls.

## Structure

```text
app.py                          # Four-tab Streamlit application
src/
  config.py                     # Validated environment settings
  main.py                       # Compatibility Streamlit launcher
  services/
    llm_service.py              # Ollama / compatible chat HTTP adapter
    pdf_service.py              # Document and Page models, PDF extraction
    chunking_service.py         # Overlapping chunks and page references
    assistant_service.py        # Summary, quiz, flashcards, retrieval, Q&A
    export_service.py           # In-memory Markdown / CSV / JSON
    file_service.py             # Existing generic file utilities
  core/
    engine.py                   # Compatibility quiz helper
    coach_engine.py             # Existing coaching helper
  templates/                    # Legacy prompts
  utils/                        # Legacy parser utilities
tests/                          # Offline unit tests for all core services
scripts/check_ui.py              # Optional offline Streamlit interaction check
pytest.ini                      # Collect only the offline suite by default
.env.example                    # Supported configuration, no real credentials
requirements.txt
```

## Setup (PowerShell, Python 3.10+)

Run from the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Copy the example only when creating your configuration; preserve an existing `.env`. If PowerShell blocks activation, use `.\.venv\Scripts\python.exe` in place of `python` throughout. The app loads `.env` from the repository root. Existing shell environment variables take precedence. Restart Streamlit after configuration edits.

If an older pip on Windows reports a certificate issuer error, retry installation with `python -m pip install --use-feature=truststore --index-url https://pypi.org/simple -r requirements.txt` to use the Windows certificate store.

### Local Ollama

Install [Ollama](https://ollama.com/download), then:

```powershell
ollama pull llama3
ollama serve
```

If the desktop application already serves Ollama, keep using that process. Configure `.env`:

```dotenv
LLM_PROVIDER=ollama
LLM_MODEL=llama3
LLM_BASE_URL=http://localhost:11434
LLM_API_KEY=
```

The model must already be installed. Ollama uses `/api/generate` with newline-delimited JSON for streaming; see the [Ollama API documentation](https://docs.ollama.com/api).

### OpenAI-compatible cloud API

Set your provider's exact model identifier and API key:

```dotenv
LLM_PROVIDER=openai_compatible
LLM_MODEL=your-provider-model-id
LLM_BASE_URL=https://api.openai.com/v1
LLM_API_KEY=your-api-key
```

For Groq, use `https://api.groq.com/openai/v1` as the base URL and a Groq model/key. Include the provider API prefix (usually `/v1`); the service appends `/chat/completions`. Choose a model/provider that supports `response_format={"type":"json_object"}`. Compatibility varies across vendors; see the [Chat Completions API reference](https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create). Generation sends document excerpts to that provider and may incur charges. Uploading alone performs local extraction and makes no model call.

### Configuration reference

| Variable | Default | Purpose |
| --- | --- | --- |
| `LLM_PROVIDER` | `ollama` | `ollama` or `openai_compatible` |
| `LLM_MODEL` | `DEFAULT_MODEL`, then `llama3` | Exact provider model ID; set explicitly for cloud |
| `LLM_BASE_URL` | Ollama URL or `https://api.openai.com/v1` | Provider API base; no endpoint suffix |
| `LLM_API_KEY` | Empty | Required for compatible cloud requests |
| `LLM_TIMEOUT` | `120` | Positive, finite read timeout in seconds; connect timeout is 10 seconds |
| `CHUNK_SIZE` | `6000` | Maximum characters per chunk, at least 500 |
| `CHUNK_OVERLAP` | `600` | Characters shared by adjacent chunks, less than chunk size |
| `RETRIEVAL_TOP_K` | `3` | Number of matching chunks supplied to Q&A, from 1 to 20 |
| `DEFAULT_MODEL` | `llama3` | Legacy fallback when `LLM_MODEL` is unset |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Legacy Ollama fallback when `LLM_BASE_URL` is unset |

Chunks are measured in characters, not tokens. Tune chunk size and retrieval count to fit your model's context window, leaving room for instructions and output. Q&A can send up to `CHUNK_SIZE * RETRIEVAL_TOP_K` characters plus page labels and instructions. Summaries process every chunk, then merge bounded batches of notes; very long documents require multiple model calls. Reduction stops with a readable error if the model fails to compress notes or exceeds eight rounds. Quiz/flashcard generation uses a synthesized summary for multi-chunk PDFs rather than truncating the input.

## Launch

```powershell
python -m streamlit run app.py
```

Open the local URL printed in the terminal (normally `http://localhost:8501`). The older `python -m streamlit run src/main.py` entry point opens the same app. The existing coaching Python helper remains available, while the web interface focuses on the four document workflows.

The provider adapter also exposes streaming for Python callers:

```python
from src.services.llm_service import LLMService

llm = LLMService()
for token in llm.stream("Explain active recall briefly."):
    print(token, end="", flush=True)
```

The UI uses complete responses to validate structured output before displaying it. Invalid JSON, wrong counts, malformed questions/cards, and invalid citation pages produce retryable errors rather than partial study material.

## Automated tests

```powershell
python -m pytest
```

Expected: all collected tests pass, with an execution target under two seconds on a warm local environment. Startup and first-run disk/antivirus overhead depend on the machine. No Ollama process, API key, sample document, or internet access is required. Tests generate tiny PDFs in memory, mock both providers, and cover PDF errors, overlapping windows, summary reduction, schema validation, retrieval/citations, streaming failures, exports, and configuration. `test_llm.py` and `test_pipeline.py` are explicit live smoke scripts excluded from normal collection; run them directly only when you intend to contact your configured provider.

For a separate offline UI interaction check, run:

```powershell
python scripts/check_ui.py
```

Expected: `UI checks passed: upload state, summary, quiz, cards, chat, downloads, reset, legacy launcher.` This exercises the Streamlit state transitions with mocked PDF extraction and AI outputs. Service tests separately use real in-memory PDFs. Streamlit may print a harmless missing `ScriptRunContext` warning from its testing harness. This optional check is separate from the fast unit suite.

## Manual acceptance checklist

Use a small PDF with selectable text, known facts, and preferably two or more pages.

| Step | Expected result |
| --- | --- |
| Upload PDF | Sidebar shows its filename, actual page count, positive cleaned-text character count, and at least one chunk. No temporary upload is written. |
| Summary | Generate each of Brief, Detailed, and Bullet Points. Output is respectively a concise paragraph, a fuller summary with headings, or a bullet list grounded in the PDF. The generated mode is labeled. |
| Quiz | Request 3 questions. Exactly 3 radios appear, each with 4 options and no preselected answer. Submit with missing answers to see a warning. Complete all answers to see `Score: X/3 (Y%)` and an explanation for each question. |
| Flashcards | Request 3 cards. `Card 1 of 3` appears with its front. Reveal shows the back; Hide removes it. Next/Previous change cards and hide the back again. |
| Ask the PDF | Ask about a known fact using document terminology. The answer appears in chat with `Source pages: N` (or multiple numbers). Check the cited page manually. Ask an unrelated question; expect `I couldn't find that information in the document.` with no sources. |
| Session persistence | Generate results, change a count or mode, reveal a card, and switch tabs. Existing results and chat remain. Generate a new quiz to reset its selections and score. |
| Document reset | Upload a different PDF or remove the upload. Prior summaries, quizzes, cards, and chat disappear; a new upload shows fresh stats. |
| Markdown export | `summary.md` contains `# Document summary` followed by the currently generated summary. |
| Quiz export | `quiz.json` is an array with exactly the generated question count. Each entry has `question`, four `options`, an `answer` matching an option, and `explanation`. |
| Flashcard JSON export | `flashcards.json` is an array with the requested count and nonempty `front`/`back` fields. |
| Anki CSV export | `flashcards.csv` starts with Anki separator/HTML/column directives, followed by two fields per card. Import into Anki as Basic notes: Front and Back map correctly, quotes/commas survive, and multiline answers display line breaks. |
| Error handling | Stop Ollama or select an invalid URL: generation shows a readable error. An empty/scanned PDF explains that OCR is required; a protected PDF asks for an unlocked copy. Existing successful results remain after a generation error. |

Generated wording is model-dependent; semantic accuracy requires manual review. Q&A uses lexical matching rather than semantic embeddings, so paraphrases and follow-up pronouns may miss relevant passages. Ask self-contained questions. Page numbers are checked against retrieved pages, but a valid citation does not prove a claim: inspect the original PDF for high-stakes use. OCR, tables with complex layouts, and image interpretation are outside this app's scope. Session data is kept in Streamlit memory, not persisted across server restarts or browser sessions.
