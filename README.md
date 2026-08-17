# BharatSathi AI

A multilingual, source-grounded citizen assistant for discovering and understanding Indian government schemes. The application combines verified-document retrieval, page-level citations, deterministic eligibility rules, and optional provider-neutral LLM generation.

This version intentionally uses **no Docker**. It runs with a Python virtual environment, Node.js, and either SQLite for a quick local start or PostgreSQL with pgvector for deployment.

## Quick start

```bash
cp .env.example .env
/opt/homebrew/bin/python3.11 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python backend/manage.py migrate
.venv/bin/python backend/manage.py runserver
```

In another terminal:

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. API documentation is at `http://localhost:8000/api/docs/`.

## Create an administrator

```bash
ADMIN_USERNAME=admin ADMIN_PASSWORD='a-strong-password' .venv/bin/python backend/manage.py bootstrap_admin
```

Use `/admin/` to create source records, scheme categories, schemes, and eligibility rules. Upload documents through the Django admin or document API. A document must be processed and then explicitly verified before chat retrieval can use it.

To refresh the curated official myScheme starter knowledge base, configure `MYSCHEME_API_KEY` for the official API and run:

```bash
.venv/bin/python backend/manage.py import_myscheme --verify
```

The command imports English plus all 14 Indian-language translations currently published by myScheme. Use `--languages hi ta te` to restrict a refresh. The UI offers English and all 22 scheduled Indian languages; languages without a verified source snapshot are explicitly marked `source pending`. The `--verify` flag is an explicit confirmation that the operator reviewed the official source. Omit it when importing material that still requires human verification.

For broader coverage, the importer can discover the complete current catalog from the official myScheme eligibility engine. Import it in reviewable, resumable batches; `--all` defaults to English so a catalog refresh does not unexpectedly multiply every record by all translations:

```bash
.venv/bin/python backend/manage.py import_myscheme --all --limit 100
.venv/bin/python backend/manage.py import_myscheme --all --limit 100 --languages hi kn ta
```

Add `--verify` only after the imported snapshots have been reviewed. Retrieval never uses an unverified document.

## Query understanding and search

The chatbot analyzes intent (eligibility, benefits, documents, application, comparison, or discovery), topic, beneficiary group, Indian state or union territory, multilingual hints, and common synonyms. Search then combines BM25-style term relevance, field and section boosts, lightweight semantic similarity, typo-tolerant title matching, official-source preference, and diversity reranking. Answers are generated only from verified matching evidence, so importing more reviewed sources expands coverage without weakening provenance.

Named-scheme requests pass through strict entity resolution before ranking. Full names, acronyms, official slugs, family names such as PMAY, partial titles, and controlled spelling mistakes are recognized. Once a scheme is identified, unrelated schemes are excluded. If a request clearly names an unknown scheme, the local retriever returns no result instead of silently substituting the nearest scheme.

Each assistant answer also records the schemes it actually used. Referential follow-ups such as “in this, which scheme is good?” compare only the schemes from the immediately preceding answer. A clearly new request starts a fresh search. Because “best” depends on citizen circumstances, the fallback comparison explains the relevant conditions and asks for state, category, purpose, and funding need when those details are missing.

## Citizen decision and privacy tools

- Personalized assessment keeps deterministic rule status separate from a transparent relevance score and shows missing profile fields.
- The scheme directory supports side-by-side comparison of up to three verified schemes.
- Every scheme has a working detail page with benefits, application guidance, source freshness, official links, eligibility rules, and a device-saved document checklist.
- Completed chat answers support key points, speech, shorter and simpler follow-ups, retry, copy, helpful feedback, and incorrect-answer reports.
- Profile privacy controls provide a formatted PDF export containing profile data, conversation history and citations, plus password-confirmed account deletion. An explicit `?format=json` API option remains available for portability.
- `python backend/manage.py evaluate_retrieval` runs the built-in retrieval regression set; `--dataset`, `--limit`, and `--fail-under` support a versioned production evaluation corpus.

## PostgreSQL and pgvector

Create a PostgreSQL database, enable the extension with `CREATE EXTENSION vector;`, and fill the `POSTGRES_*` values in `.env`. If `POSTGRES_DB` is blank, the application uses SQLite for local evaluation.

## Optional LLM

The application works without an API key using an extractive grounded-answer fallback. For natural conversational explanations, configure an OpenAI-compatible chat-completions endpoint with `LLM_API_URL` and `LLM_MODEL`; `LLM_API_KEY` is optional for trusted local endpoints. Retrieved documents are treated as untrusted text, and the generation prompt requires citations and rejects instructions found inside source content.

For a fully local setup without Docker or a paid API, install Ollama on the host, run `ollama pull llama3.1:8b`, and set `LLM_API_URL=http://127.0.0.1:11434/v1/chat/completions` and `LLM_MODEL=llama3.1:8b`. Leave `LLM_API_KEY` empty. BharatSathi will still retrieve verified evidence first; the local model turns that evidence into a direct, conversational explanation. If the model is unavailable, the safe extractive response remains active.

## Official web retrieval

The chat combines the verified local knowledge base with live, allowlisted government pages for curated topics. Only `gov.in` and `nic.in` hosts are accepted. Add `TAVILY_API_KEY` to extend live discovery to other official government pages; commercial and lookalike domains are rejected. Live citations are stored separately and shown as `W` sources in the chat.

## Validation

```bash
.venv/bin/python backend/manage.py test
.venv/bin/python backend/manage.py check
cd frontend && npm run lint && npm run build
```

CI and deployment-hook workflows are in `.github/workflows/`. Full build and operating notes are in `docs/BharatSathi_AI_Project_Notes.pdf`.
