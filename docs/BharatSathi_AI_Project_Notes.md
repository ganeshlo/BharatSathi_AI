# BharatSathi AI
## Project Architecture, Build Notes, and Operating Guide

Version 1.0 — Non-Docker implementation

### 1. Purpose

BharatSathi AI helps citizens discover and understand government schemes through multilingual interactions. The interface offers English plus all 22 languages in the Eighth Schedule of the Constitution. The official starter source currently publishes verified records in English and 14 Indian languages; other selections are transparently marked as awaiting source material. It is deliberately not a general chatbot. Answers are built from administrator-verified government documents, preserve source metadata, and show page-level citations. Eligibility results are informational assessments and never official government decisions.

### 2. Delivered scope

The project includes a React/Vite citizen application; a Django REST API; JWT login and refresh; user profiles and language preference; scheme search and details; conversation history; a grounded chat service; citations; structured eligibility assessment; feedback storage; a protected administration area; PDF/TXT ingestion; document chunking and vector storage; an official myScheme importer; audit logs; API documentation; automated tests; and CI/CD workflows. Docker is not used.

No fabricated government scheme is shipped. A curated starter set of 26 schemes can be synchronized from the Government of India myScheme platform. The same importer can discover the complete current official catalog for controlled batch ingestion, while every record still passes through the verified-source workflow before chat retrieval can use it.

### 3. Architecture

The browser application calls the Django REST API. Django owns authentication, permissions, scheme records, profiles, conversations, document state, eligibility rules, and citations. The knowledge service extracts PDF or text pages, normalizes and chunks text, builds 384-dimensional deterministic embeddings, and stores them in a pgvector-compatible field. The chat service retrieves only chunks whose document status is VERIFIED. It either calls a configured provider-compatible LLM endpoint or produces an extractive grounded response locally.

Request path: React UI -> REST API -> domain service -> PostgreSQL/pgvector -> retrieval -> grounded generation -> citation records -> UI.

### 4. Repository structure

- backend/config: settings, root routing, WSGI and ASGI.
- backend/users: registration, current-user endpoint, and citizen profiles.
- backend/schemes: scheme categories, official sources, schemes, search, and public detail APIs.
- backend/knowledge: document upload, extraction, chunking, embeddings, retrieval, verification, and audit logs.
- backend/chat: conversations, messages, grounded answer generation, and citations.
- backend/eligibility: structured rules and deterministic comparison engine.
- backend/feedback: user ratings and comments.
- frontend/src: responsive React experience and API client.
- .github/workflows: CI and deployment-hook CD pipelines.
- docs: this guide and its PDF build script.

### 5. Data model

UserProfile stores citizen details and the English/Kannada preference. SchemeCategory groups schemes. GovernmentSource records the department and official URL. Scheme stores the published summary, benefits, documents, process, state, status, and last verification time. Document stores a versioned upload and its lifecycle. DocumentChunk stores page text, metadata, and a 384-dimensional vector. EligibilityRule records a field, operator, expected value, description, and source page. Conversation and Message preserve chat history. Citation connects an assistant message to the exact retrieved chunk. Feedback stores ratings. AuditLog records sensitive document operations.

Important constraints prevent duplicate document versions and duplicate chunk indexes. Indexes support scheme status/state and document-page lookups.

### 6. Document trust lifecycle

An administrator first creates an official source and scheme metadata. A PDF or TXT file is uploaded with title, language, source URL, and version. The file is validated to a 10 MB maximum and an allowed extension. Processing calculates a SHA-256 checksum, extracts page text, cleans whitespace, creates overlapping chunks, builds vectors, and sets the state to PROCESSED. Empty or unreadable files become FAILED and retain a readable error. A human administrator must then explicitly move a processed document to VERIFIED. Chat retrieval ignores UPLOADED, PROCESSING, PROCESSED, FAILED, and ARCHIVED documents.

Scanned image-only PDFs require an OCR service in a later version; the current processor reports that no readable text was found.

### 7. RAG and grounding

The query analyzer identifies user intent (eligibility, benefits, required documents, application, comparison, or discovery), policy domain, beneficiary group, Indian state or union territory, multilingual concept hints, and common synonyms. Named-scheme requests first pass through strict entity resolution using normalized full names, acronyms, official slugs, family aliases such as PMAY, distinctive partial titles, and controlled whole-title typo similarity. A confident identity match becomes a hard filter before ranking; an explicitly requested but unknown name yields no local match rather than substituting an unrelated scheme. Retrieval then combines BM25-style lexical relevance, title and category weighting, intent-sensitive section boosts, lightweight semantic similarity, typo-tolerant title matching, geography, official-source preference, query coverage, and diversity reranking. Large collections first use a database candidate stage capped at 5,000 chunks, with a safe fallback for misspellings that have no direct term match. Discovery questions prefer one strong result per scheme, while detailed questions can use multiple internal supporting sections from one scheme. Locally generated answers consolidate those sections into one visible source card per scheme. A vector collision can never establish relevance by itself: a candidate must also carry textual, domain, or audience evidence.

Queries can also use live official-web retrieval. Curated government pages work without a search key, while an optional Tavily key expands discovery. Results are accepted only from `gov.in` and `nic.in`, stored with retrieval timestamps, and displayed as distinct `W` citations. Commercial pages are never presented as verified sources. Explicit criminal-law questions are stopped before retrieval because the knowledge base covers schemes rather than legal statutes. This provides a portable SQLite baseline and a clean seam for indexed PostgreSQL full-text and native pgvector candidate generation at larger scale.

If no verified chunk scores above zero, the assistant says that available evidence is insufficient. If evidence exists, the provider-neutral generation layer constructs a source-only prompt, marks retrieved instructions as untrusted, requires numbered citations, sets temperature to zero, and appends a non-official guidance disclaimer. Without an external LLM, the service returns concise retrieved passages with the same citations. Each answer stores its distinct ranked scheme matches. A referential follow-up such as “in this, which scheme is good?” resolves only against the immediately preceding answer, compares that verified set, and explains that the best fit depends on state, beneficiary category, purpose, funding need, and scheme conditions. Short eligibility continuations such as “below 17 age person can apply?” also inherit the previous scheme even without an explicit pronoun. Numeric age questions receive a direct answer by comparing the requested age with the verified minimum and maximum joining ages; a focused result emits one supporting citation. If the citizen explicitly names a different scheme or asks for a new scheme category, the earlier context is not reused.

### 8. Eligibility engine

The engine accepts age, state, occupation, education, annual income, category, gender, and purpose. Each scheme rule uses one of eq, neq, gte, lte, in, or contains. Known values are compared deterministically; the LLM cannot invent rules. Failed rules yield DOES_NOT_APPEAR_ELIGIBLE. Missing required fields yield MORE_INFORMATION_REQUIRED. Otherwise the result is POTENTIALLY_ELIGIBLE. Each result contains matched reasons, failed conditions, missing fields, scheme source data, and a disclaimer.

### 9. API summary

Authentication: POST /api/auth/register/, /login/, and /refresh/.

Users: GET /api/users/me/; GET or PUT /api/users/profile/.

Schemes: GET /api/schemes/ and /api/schemes/{id}/; POST /api/schemes/search/.

Chat: POST /api/chat/; GET /api/conversations/; GET or DELETE /api/conversations/{id}/.

Eligibility: POST /api/eligibility/check/.

Sources and feedback: GET /api/sources/{id}/; POST /api/feedback/.

Administration: GET or POST /api/admin/documents/; POST process and verify actions; GET extracted chunks. All administration endpoints require staff status.

Documentation and operations: GET /api/docs/, /api/schema/, and /api/health/.

### 10. Frontend experience

The landing page explains verified answers, eligibility reasoning, and multilingual support. Registration and login use JWT. The dashboard provides shortcuts to chat, scheme exploration, assessment, history, and profile. A project-wide light/dark theme system follows the device preference on first use, provides toggles on public, authentication, desktop, and mobile navigation surfaces, saves the citizen's choice, and applies accessible dark surfaces across forms, tables, cards, scheme results, citations, chat, voice controls, and highlighted content. The refined dark visual language uses layered forest backgrounds, translucent headers, graduated card surfaces, mint primary lighting, restrained saffron emphasis, stronger focus states, and consistent depth rather than flat black panels. The chat workspace uses the application sidebar as its single navigation system, with a compact new-chat action in the assistant header. The header keeps the assistant identity and equally sized action controls aligned on desktop and progressively simplifies them on small screens. Citizen messages use compact right-edge bubbles with a profile initial, while assistant messages remain left-aligned with a distinct bot identity; responsive widths keep both sides readable on phones. While the server retrieves and verifies evidence, the interface shows a source-checking indicator. Once the complete grounded answer is ready, it is presented progressively word by word with punctuation-aware pauses, a live cursor, and automatic scroll following. During retrieval or progressive writing, the Send control becomes a square Stop control. It aborts the pending browser request when possible, immediately cancels the word renderer, preserves already displayed text with a stopped label, hides incomplete answer actions and citations, and re-enables the composer for a different question. Citations and answer actions appear only after progressive rendering finishes normally. The workspace includes guided starter prompts, a clear scope notice, structured explanatory answers, verified-source cards, language status, and a responsive multiline composer. Browser speech recognition supports microphone dictation in the selected language, with visible listening and permission feedback; citizens review the transcript before sending. Assistant messages include listen and stop controls backed by browser speech synthesis. Voice starts enabled on every visit. A master Voice On/Off control disables microphone listening and spoken playback only after the citizen explicitly turns it off for the current session, while preserving typing and visual highlighting. A voice selector filters the device's installed voices for the selected answer language, remembers the citizen's choice locally, and falls back to the system voice when no matching selection is available. Long answers are divided into sentence-sized speech chunks, while guarded playback sessions prevent canceled or older utterances from interrupting new playback. An AI key-points action selects short actionable excerpts from benefits, likely eligibility, required documents, and application steps. Only the scheme titles, labels, and visibly highlighted excerpt text are sent to focused speech synthesis; unhighlighted remainder, sources, citations, and disclaimers are excluded. Availability and voice quality depend on the browser, operating system, installed language voices, microphone permission, and network support provided by the browser. A lightweight conversational layer handles greetings, wellbeing, thanks, goodbyes, identity questions, and help requests in English, Hindi, and Kannada without running irrelevant scheme searches. Grounded fallback answers organize available evidence under what the scheme is, benefits, likely eligibility, documents, application steps, and source references instead of returning raw search fragments. Scheme cards show category, jurisdiction, source department, and verification status. The eligibility form prefills known profile values and groups results by status. Staff users receive a knowledge-operations screen for processing and verifying documents. The layout adapts to mobile screens.

Generated answer text safely recognizes `https://`, `http://`, `www.` and Markdown-formatted links and opens them in a separate tab with opener isolation. Numbered local and web references such as `[1]` and `[W1]` are clickable page anchors that highlight the matching verified-source card. Scheme descriptions, benefits, document items, eligibility descriptions, and application instructions use the same safe link renderer. Extractive source numbering is contiguous after internal chunk consolidation, so every visible reference resolves to an existing card.

Citizen messages expose copy and edit controls. Editing is a server-backed conversation branch operation: ownership is verified, the selected user message is replaced, later messages and citations in that branch are removed through model relationships, and a new grounded answer is generated from the edited point. Editing the first question also updates the conversation-history title. The chat canvas uses a wider reading column, calm sage surfaces, a floating translucent header, and a floating bottom composer. Extra message padding and scroll padding keep generated content visible above the composer. Voice enablement and device-voice selection remain grouped directly beneath the input, while edit status and cancellation appear above it. Desktop hover controls become permanently visible on narrow touch screens.

### 11. Local setup without Docker

Install Python 3.11, Node.js, npm, and optionally PostgreSQL 14+ with pgvector. Copy .env.example to .env. Create a virtual environment with python3.11 -m venv .venv. Install backend packages with .venv/bin/pip install -r requirements.txt. Run migrations with .venv/bin/python backend/manage.py migrate. Start Django with .venv/bin/python backend/manage.py runserver. In a second terminal, enter frontend, run npm install, then npm run dev. Open localhost:5173. The API runs at localhost:8000.

For a zero-configuration evaluation, leave POSTGRES_DB empty and SQLite is used. For the intended persistent environment, create a PostgreSQL database, run CREATE EXTENSION vector, and configure POSTGRES_DB, POSTGRES_USER, POSTGRES_PASSWORD, POSTGRES_HOST, and POSTGRES_PORT.

### 12. Administration and content onboarding

Set ADMIN_USERNAME and ADMIN_PASSWORD temporarily in the shell and run the bootstrap_admin management command. Sign in to the Django admin. Create a GovernmentSource using a real department name and official government URL. Create a category and scheme using only verified information. Add structured eligibility rules with their source pages. Upload the original government document. Process it, inspect chunks if necessary, and explicitly verify it. Test citizen questions and confirm every material claim maps to a citation. Archive old documents rather than silently replacing them, and create a new version record.

For the curated starter set, configure an authorized MYSCHEME_API_KEY and run `.venv/bin/python backend/manage.py import_myscheme --verify`. The command imports scheme descriptions, benefits, eligibility text, exclusions, application guidance, required documents, official references, FAQs, ministry metadata, and provenance for 26 schemes in English and every translation published by the official platform. A `--languages hi ta te` option can restrict a refresh. The local workspace contains 354 verified, language-tagged snapshots across 15 source languages. The `--verify` switch is the operator's explicit confirmation; omit it when imported records still need review.

For broader coverage, run `.venv/bin/python backend/manage.py import_myscheme --all --limit 100` in reviewable batches. The `--all` mode discovers scheme slugs from the current official catalog and defaults to English; add `--languages hi kn ta` for selected translations. It does not bypass provenance or verification. A complete import requires the official API credential, time for rate-limited batch processing, and human review before adding `--verify`. "All knowledge" therefore means all reviewed information needed for the supported government-scheme scope: scheme purpose, benefits, eligibility, exclusions, documents, application steps, ministry and jurisdiction, official references, FAQs, language, source date, and version. It does not mean unverified internet content or unrelated open-domain legal, medical, or financial advice.

### 13. Security controls

JWT access tokens expire after 30 minutes and refresh tokens after seven days. Global authentication is required except for registration, login, public schemes, sources, health, and documentation. Administration requires staff status. Password validation, throttling, CORS allowlists, upload size/type checks, checksum tracking, ORM queries, audit logs, and environment-based secrets are enabled. Internal prompts and API credentials are never returned by APIs. Uploaded documents cannot self-verify. Retrieved text is explicitly treated as untrusted prompt content.

Production must use HTTPS, a long unique DJANGO_SECRET_KEY, DEBUG=false, restrictive host/CORS values, managed secret storage, database TLS, backup/restore testing, malware scanning, and an isolated background processor for PDFs.

### 14. CI/CD without Docker

The CI workflow runs for pushes and pull requests. It installs Python 3.11 dependencies, checks for missing migrations, migrates a clean database, runs backend tests, performs Django deployment checks, installs frontend dependencies with npm ci, lints, and creates a production build. The CD workflow runs only after CI succeeds on main. It calls optional backend and frontend deployment hooks stored as encrypted repository secrets. This is hosting-platform neutral and introduces no container dependency.

Set BACKEND_DEPLOY_HOOK and FRONTEND_DEPLOY_HOOK only after choosing hosting platforms. Database migrations should be executed by the backend platform's release command before new application processes receive traffic.

### 15. Testing performed

Backend tests cover registration, JWT login, profile updates, authenticated data export, password-confirmed account deletion, feedback ownership, stable embeddings, chunking, query intent/domain/audience/region analysis, multilingual expansion, named-scheme resolution, official-catalog parsing, criminal-law scope isolation, recommendation clarification, deterministic eligibility, relevance-score separation, missing eligibility information, document processing, and explicit verification. The retrieval evaluation command measures expected-scheme recall against either its smoke set or a supplied versioned JSON corpus; it can enforce a CI threshold once production fixtures are available. Django system checks and migrations are validated. The frontend passes static linting and a Vite production build. CI runs all application test suites from a clean environment.

### 15.1 Citizen decision tools

The scheme directory can compare up to three verified schemes across category, jurisdiction, benefits, documents, and verification date. Every scheme card now opens a complete detail route containing benefits, application guidance, official-source access, freshness information, structured eligibility conditions, and a browser-saved document checklist. The eligibility workspace preserves deterministic statuses while adding a transparent relevance score, reasons for ranking, missing personalization fields, and available checklist items; the score is never described as an eligibility probability. Chat requests asking for a personal recommendation prompt for missing state, age, occupation, or support type instead of guessing. Completed answers provide shorter, simpler, retry, copy, helpful, and incorrect-report actions. Incorrect reports are authorization-checked against conversation ownership. Profile privacy controls provide a formatted PDF export containing account details, profile fields, complete conversation history, citations, timestamps and page numbers, together with password-confirmed permanent account deletion. The authenticated API retains `?format=json` as an explicit portability option, but the citizen-facing download is PDF by default.

### 16. Build sequence used

The repository was initialized from an empty directory. A Python 3.11 virtual environment and Vite React project were created. Django was divided into domain applications. Models and migrations were added first, followed by serializers, permissions, services, APIs, administration, tests, the React interface, responsive styling, environment templates, CI/CD, documentation, and final verification. No Dockerfiles or Compose configuration were introduced.

### 17. Known boundaries and next production steps

The repository intentionally contains no fabricated government records. The complete-catalog importer is repeatable, but a content team must still review new and updated records before verification. Kannada UI support is present, but production-quality answers in every supported language require native-language evaluation. The hybrid ranker is a strong portable baseline; indexed PostgreSQL full-text search, a production multilingual embedding model, native pgvector candidate retrieval, and learned reranking are appropriate when the corpus and evaluation set justify them. Scanned PDFs need OCR. Synchronous document processing should move to a background queue for large imports. Malware scanning, observability, backups, retention policies, and a representative multilingual evaluation dataset should be completed before public production use. Evaluation scores must never be invented.

### 18. Future Docker adoption

Docker can be added later without redesigning the application. Configuration already comes from environment variables; frontend, backend, data, and processing concerns are separated; dependencies are pinned; migrations and health checks exist; and persistent uploads are outside application code. Future containerization would add frontend and backend images, a worker image, Compose for local orchestration, image scanning in CI, and registry-based deployment. It is not required by the current build.

### 19. Final operating principle

BharatSathi must prefer saying that evidence is insufficient over presenting an unsupported government claim. Verified sources, version history, deterministic rules, human review, visible citations, and a clear non-official disclaimer are the trust foundation of the project.
