# Document Assistant

Understand meeting notes, articles, reports, emails, essays, and study material in one Streamlit workspace. Generate summaries, interactive quizzes, flashcards, and document-grounded answers. **Demo Mode works immediately without Ollama, an API key, or an internet connection.**

## Quick start: no external model required

From the repository root (Python 3.10+):

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Open the printed local URL, normally `http://localhost:8501`. The browser starts in **Demo Mode (offline)**. Choose **Paste text**, paste the example below, and click **Load text**:

```text
Orion launches Monday. Maya owns testing. Budget is 500 dollars.
```

Expected analytics: **1 section, 10 words, 0.05 minutes reading time, 3.33 words per sentence**. Key terms: `budget, dollars, launches, maya, monday, orion, owns, testing`. In Summary, click **Generate summary**; the brief General Reader summary is:

```markdown
**Key ideas**

Orion launches Monday. Budget is 500 dollars.
```

Ask **Who owns testing?** to receive:

```markdown
**Key ideas:** Maya owns testing. [Page 1]
```

The source caption shows `Source pages/sections: 1`. For text/Markdown/pasted inputs, numeric citations refer to sections; for PDFs they refer to original PDF pages.

## Inputs and analytics

- Upload `.pdf`, UTF-8 `.txt`, or UTF-8 `.md` files, or paste text with an optional title.
- Text/Markdown paragraphs separated by blank lines become numbered sections. PDF pages keep their original numbering, including blank pages.
- Every format produces the same `Document`: title, source type, page/section count, character count, word count, and per-section text.
- Statistics are computed locally as soon as a document loads: word count, reading time at 200 words/minute, average sentence length, and up to eight frequent key terms with common English stopwords removed.
- Word counts include numbers; key terms omit numbers and words shorter than three characters. Ties are alphabetical. Sentence boundaries use punctuation followed by whitespace, or line breaks; these are approximate text statistics.
- Overlapping chunks preserve source references and bound external model inputs. Demo Q&A tracks the specific page/section containing its selected sentence.
- Scanned PDFs require OCR first. Complex PDF layouts may extract imperfectly. Other file types and non-UTF-8 text display a readable input error.

## Four document workflows

1. **Summary:** Brief, Detailed, or Bullet Points, plus Markdown download.
2. **Interactive Quiz:** Request 1–50 multiple-choice questions. Complete all answers, submit to see a score and explanations, and download JSON.
3. **Flashcards:** Request 1–50 cards. Reveal/hide answers, navigate cards, and download Anki CSV or JSON.
4. **Ask the Document:** Chat history, matching evidence, and checked page/section references. Ask self-contained questions using document terms.

Results survive widget reruns and tab changes. A new document, provider, or persona clears generated results. **Clear workspace** explicitly clears the active workspace; removing an upload by itself retains the loaded document so saved workspaces remain usable independently of the uploader.

## Demo Mode and external providers

The sidebar lets you switch providers without editing configuration or restarting. Demo Mode runs locally and never makes provider HTTP calls. Its deterministic outputs use real document sentences:

- Summaries select sentences spread across the document, with persona-specific headings.
- Quizzes and flashcards mask terms in actual sentences and include their answers/evidence. The same source may be reused when the requested count exceeds the available facts.
- Q&A returns the best keyword-matching sentence with its actual source page/section, or a document-insufficiency response when there is no match.
- Demo outputs are an extractive preview, not generative reasoning. Quiz distractors are simple alternatives, and persona changes adapt labels/focus while keeping facts verbatim.

For Python callers, `LLM_PROVIDER=demo` also selects the local provider. Typed demo tasks use `DemoRequest` from `src.services.demo_service`; this avoids brittle parsing of natural-language prompts. The regular `generate`, `generate_json`, and `stream` adapter methods remain available. The browser uses complete responses to validate structured results before display.

### Ollama

Install [Ollama](https://ollama.com/download), then run `ollama pull llama3`. Start its service with `ollama serve` if the desktop application is not already serving it. Create `.env` from `.env.example` only if you do not already have one, then configure:

```dotenv
LLM_PROVIDER=ollama
LLM_MODEL=llama3
LLM_BASE_URL=http://localhost:11434
LLM_API_KEY=
```

Choose **Ollama (local)** in the sidebar. The legacy `python -m streamlit run src/main.py` command launches the same interface.

### OpenAI-compatible API

```dotenv
LLM_PROVIDER=openai_compatible
LLM_MODEL=your-provider-model-id
LLM_BASE_URL=https://api.openai.com/v1
LLM_API_KEY=your-api-key
```

For Groq, use `https://api.groq.com/openai/v1` and a supported Groq model/key. Choose **OpenAI-compatible API** in the sidebar. The adapter appends `/chat/completions` to the base URL. Use a model/provider supporting JSON object response format. Generation sends excerpts to that provider and may incur charges; uploading and analytics remain local.

The browser defaults to Demo Mode on a fresh connection. `.env` supplies external-provider settings and sets the default provider for Python helpers. When switching to a different external provider family from the configured one, the sidebar uses that family's standard base URL; configure `LLM_PROVIDER`, model, and URL together for a custom endpoint. Restart after editing `.env`; changing the sidebar provider itself needs no restart. Shell environment variables override `.env`.

### Personas

| Persona | Prompt focus |
| --- | --- |
| General Reader | Clear, plain-English explanations |
| Student | Study notes, exam-style questions, definitions |
| Professional | Executive takeaways and explicitly stated action items |
| Researcher | Technical depth, methodology, limitations, precise citations |

The selected persona is included in every external summary, quiz, flashcard, and Q&A prompt. Changing it starts fresh results for the loaded document. Demo Mode reflects the choice in headings and activity wording rather than inventing new interpretations or actions.

### Configuration reference

| Variable | Default | Purpose |
| --- | --- | --- |
| `LLM_PROVIDER` | `ollama` in Python helpers | `demo`, `ollama`, or `openai_compatible`; browser defaults to Demo |
| `LLM_MODEL` | `DEFAULT_MODEL`, then `llama3` | External model identifier; browser Demo shows `local-extractive` |
| `LLM_BASE_URL` | Ollama URL or `https://api.openai.com/v1` | Provider API base |
| `LLM_API_KEY` | Empty | Compatible API credential; never included in saved workspace settings |
| `LLM_TIMEOUT` | `120` | Read timeout in seconds; connection timeout is 10 seconds |
| `CHUNK_SIZE` | `6000` | Characters per chunk, minimum 500 |
| `CHUNK_OVERLAP` | `600` | Overlap characters, less than chunk size |
| `RETRIEVAL_TOP_K` | `3` | Matching chunks supplied to Q&A, from 1 to 20 |
| `DEFAULT_MODEL` | `llama3` | Legacy fallback when `LLM_MODEL` is unset |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Legacy Ollama URL fallback |

Chunk sizes are character counts, not token counts. Q&A may send `CHUNK_SIZE * RETRIEVAL_TOP_K` characters plus instructions. Choose values that fit your model's context window. External summaries process all chunks and hierarchically compress notes before merging; they stop with a readable error if reduction fails or exceeds eight rounds. Multi-chunk external quizzes/flashcards use synthesized notes rather than truncating the source.

If older pip on Windows reports a certificate issuer error, retry installation using the Windows certificate store:

```powershell
.\.venv\Scripts\python.exe -m pip install --use-feature=truststore --index-url https://pypi.org/simple -r requirements.txt
```

## Local saved sessions

Enter a **Session name** and click **Save session**. Open **Saved sessions**, select an entry, then use **Load session** or **Delete session**.

- Versioned JSON files live in `data/sessions/` on the machine running Streamlit. `data/` is ignored by Git.
- Saved content includes document text and metadata, persona/provider choice, summaries, quizzes and submitted answers, flashcards and reveal/navigation state, and Q&A history.
- API keys, API URLs, and external model settings are not serialized. A loaded external-provider session uses that machine's current configuration.
- Save creates a new snapshot each time; labels need not be unique. Entries include UTC timestamps and short identifiers to distinguish them.
- Loading restores results without another model call or re-upload. Reopening Streamlit after a restart can load the saved source and results.
- Deleting a snapshot leaves the currently open workspace intact. Damaged or unsupported session files are skipped in the list; direct loads report an error.
- Files are local plaintext, not encrypted. On a shared Streamlit server, sessions share the same storage folder; this app has no user accounts or access isolation.

Exports remain available: summaries as `.md`, quizzes as `.json`, and flashcards as `.json` or Anki `.csv`. The CSV contains Anki separator/HTML/column directives and Front/Back fields; quoted punctuation and multiline content are preserved.

## Structure

```text
app.py                           # Thin Streamlit launcher
src/
  config.py                      # Validated provider/chunk settings
  main.py                        # Legacy Streamlit launcher
  core/
    presets.py                   # Four persona instructions and local labels
    engine.py                    # Compatibility quiz helper
    coach_engine.py              # Existing coaching helper
  services/
    llm_service.py               # Demo/Ollama/compatible API adapter
    demo_service.py              # Deterministic local document workflows
    document_service.py          # Unified input and document serialization
    pdf_service.py               # PDF extraction and shared Document/Page types
    analytics_service.py         # Standard-library text statistics
    chunking_service.py          # Overlapping windows with source passages
    assistant_service.py         # Persona-aware workflows and retrieval
    storage_service.py           # Validated atomic local JSON snapshots
    export_service.py            # Markdown, CSV, JSON exports
    file_service.py              # Existing file utilities
  ui/
    __init__.py                  # Compose sidebar and four tabs
    state.py                     # State keys, reset, snapshot, restore
    sidebar.py                   # Providers, personas, inputs, analytics, sessions
    tabs.py                      # Independent workflow render functions
tests/                           # Fast offline unit tests
scripts/check_ui.py              # Real Demo Mode interactions, temporary storage
pytest.ini                       # Offline unit-test collection
```

## Verification

No new third-party packages were added for Phase 2. The existing dependency set is Streamlit, pypdf, requests, python-dotenv, and pytest.

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe scripts/check_ui.py
```

Expected: all unit tests pass, including the original 69 tests and new document, analytics, persona, local provider, storage, and UI-state tests. The UI check runs actual Demo Mode and service logic, mocks only the upload widget/environment settings, uses a temporary session directory, and forbids HTTP. It prints `UI checks passed: modular UI, Demo Mode, pasted text, TXT/MD, analytics, personas, quiz, cards, chat, exports, save/load/delete, legacy launcher.` A missing `ScriptRunContext` testing-harness warning can be ignored.

The root `test_llm.py` and `test_pipeline.py` remain explicit live smoke scripts and are excluded from default pytest collection.

### Browser acceptance checklist

1. Use the quick-start example in Paste text. Check the exact analytics and brief summary above.
2. Save the same text as `notes.txt` and `notes.md` in UTF-8 and upload each. Expect source types `txt` and `md`, one section, ten words, and identical analytics. Inserting a blank line between sentences produces separate numbered sections.
3. Choose Professional, then Generate summary. Expect the `Executive takeaways` heading and actual Orion/Budget sentences. Other personas use `Key ideas`, `Study notes`, or `Evidence and methodology` headings.
4. Request three quiz questions. Expect three blank-completion questions, four options each, and no preselection. Unanswered submission shows a warning. Choose each missing term from its quoted document sentence; all correct answers yield `Score: 3/3 (100%)` plus explanations.
5. Request three flashcards. Expect `Card 1 of 3`, a masked document sentence, and a revealed back containing its term and original sentence. Next/Previous navigate and hide the answer.
6. Ask Who owns testing? Expect the Maya sentence, `[Page 1]`, and source section 1. Ask about neutrinos; expect `I couldn't find that information in the document.` without sources. With blank-line-separated paragraphs, Maya is section 2.
7. Download all four export formats and confirm their counts/content match the visible results. Anki imports Front/Back columns without treating directives as cards.
8. Save as Launch notes, Clear workspace, and Load session. Expect the same source, persona/provider, summary, quiz score/selections, card index, and chat without API calls. Restart Streamlit and load again to confirm disk persistence.
9. Delete the saved entry. Expect it to disappear from Saved sessions while the open workspace remains usable.

External model output varies and should be checked against the source. Lexical retrieval may miss paraphrases and pronouns. Checked source numbers cannot guarantee the factual correctness of external-model claims; inspect important citations in the original document.
