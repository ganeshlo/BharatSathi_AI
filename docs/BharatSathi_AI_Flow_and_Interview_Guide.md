# BharatSathi AI
## Complete Project Flow and Interview Preparation Guide

**Prepared from the implemented project as of 17 August 2026**

This guide explains how BharatSathi AI is designed, how a request travels through the system, why the project uses verified-source retrieval, which algorithms are implemented, how the frontend and backend communicate, and how to discuss the project confidently in a technical interview.

### 1. Project in one sentence

BharatSathi AI is a multilingual, source-grounded assistant that helps Indian citizens discover government schemes, understand benefits and eligibility, prepare required documents, and reach official application sources without treating generated guidance as an official eligibility decision.

### 2. Problem being solved

Government-scheme information is distributed across ministries, state portals, PDFs, eligibility rules, and application websites. Citizens may not know the exact scheme name, may ask in informal English or an Indian language, and may receive outdated or unrelated results from a generic search. BharatSathi solves this by importing reviewed official information into a controlled knowledge base, understanding the user's exact intent, retrieving only relevant verified evidence, and showing citations with the answer.

### 3. Main project goals

- Make government-scheme discovery conversational and understandable.
- Preserve exact scheme identity so PM-KISAN is not replaced by a similar scheme.
- Answer targeted questions from targeted sections, such as documents, benefit amount, eligibility, or where to apply.
- Support conversational follow-ups without incorrectly carrying old context into a new topic.
- Provide page-level or official-web citations.
- Keep deterministic eligibility checks separate from conversational recommendations.
- Support English and all 22 scheduled Indian languages in the interface, while clearly marking languages whose verified source snapshots are pending.
- Protect user data through authenticated access, PDF export, and password-confirmed account deletion.

### 4. Technology stack

- Frontend: React 19, React Router, Axios, Lucide React, browser Speech Recognition, browser Speech Synthesis, CSS, and Vite.
- Backend: Python 3.11, Django 5.2, Django REST Framework, SimpleJWT, django-cors-headers, and drf-spectacular.
- Database: SQLite for convenient local work; PostgreSQL with pgvector is supported for deployment.
- Document processing: pypdf for PDF text extraction and SHA-256 checksums for document identity.
- Vector storage: pgvector `VectorField` with 384 dimensions.
- PDF generation: ReportLab.
- Testing and automation: Django tests, Oxlint, Vite production build, GitHub Actions CI, and deployment hooks for CD.
- Optional natural-language generator: any OpenAI-compatible endpoint, including a local Ollama server without Docker.

### 5. High-level architecture

FLOW: Citizen Browser -> React/Vite Frontend -> Axios JWT Client -> Django REST API -> Query Planner -> Verified Retrieval -> Extractive Formatter or Optional LLM -> Citations -> React Chat UI

The frontend is responsible for interaction and presentation. Django owns authentication, business rules, conversations, retrieval, citations, eligibility checks, and administrative workflows. The database stores structured schemes, verified documents and chunks, user profiles, messages, citations, and feedback.

### 6. Repository structure

- `frontend/src/main.jsx`: React entry point.
- `frontend/src/App.jsx`: routing, contexts, pages, chat, voice, profile, and scheme interfaces.
- `frontend/src/api.js`: Axios client, JWT attachment, and token refresh.
- `frontend/src/index.css`: global design tokens and base styles.
- `frontend/src/App.css`: page, chat, responsive, voice, and dark-mode styles.
- `backend/config`: Django settings and root routing.
- `backend/users`: registration, profiles, authentication-related profile APIs, export, and deletion.
- `backend/schemes`: structured scheme catalogue and official-source metadata.
- `backend/knowledge`: documents, chunks, processing, query planning, retrieval, imports, and retrieval evaluation.
- `backend/chat`: conversations, messages, answer generation, citations, and web-source integration.
- `backend/eligibility`: deterministic eligibility rules and assessment.
- `backend/feedback`: answer ratings and comments.
- `scripts`: project PDF generation.
- `.github/workflows`: CI and CD automation.

---

## Part I — Complete Runtime Flow

### 7. Application startup flow

The Django backend loads environment variables from `.env`, selects SQLite or PostgreSQL, configures REST authentication and throttling, registers project applications, and exposes API routes. The React frontend starts through `main.jsx`, imports global CSS, renders `App`, creates routing, and provides theme and authentication context to all pages.

FLOW: `index.html` -> `main.jsx` -> `App` -> `ThemeProvider` -> `BrowserRouter` -> `AuthProvider` -> `Routes` -> Selected Page

### 8. Authentication flow

1. The user registers through `POST /api/auth/register/` or logs in through `POST /api/auth/login/`.
2. Django returns JWT access and refresh tokens.
3. React stores the tokens in browser `localStorage`.
4. The Axios request interceptor adds `Authorization: Bearer <access-token>` to API requests.
5. If an API returns HTTP 401, the response interceptor uses the refresh token at `/api/auth/refresh/` and retries the original request.
6. `AuthProvider` fetches `/api/users/me/` and stores the current user and profile.
7. `Protected` routes redirect unauthenticated users to `/login`.

The current browser-storage approach is convenient for this project. In a higher-risk production environment, HttpOnly secure cookies can reduce token exposure to injected JavaScript.

### 9. User profile and language flow

The `UserProfile` model stores name, age, state, district, occupation, education, annual income, category, gender, and preferred language. A Django signal automatically creates a profile when a user account is created. The dashboard and profile pages save language changes to `/api/users/profile/`. The Chat component reads the saved language and sends it with each question. The backend prefers a verified document in that language and otherwise explains when a verified source snapshot is unavailable.

### 10. Scheme information onboarding flow

1. An administrator creates or imports a government source and scheme record.
2. An official file or snapshot is uploaded as a `Document` with status `UPLOADED`.
3. Processing changes the status to `PROCESSING`.
4. pypdf extracts text page by page for PDFs; text files are read directly.
5. Clean text is split into overlapping chunks of approximately 900 characters with 150-character overlap.
6. Every chunk receives page metadata and a normalized 384-dimensional deterministic vector.
7. A SHA-256 checksum is recorded for traceability and duplicate awareness.
8. Successful processing produces status `PROCESSED`; failures produce `FAILED` with an error message.
9. A human administrator explicitly verifies the processed document.
10. Only status `VERIFIED` documents are searchable by chat.

FLOW: Official Source -> Upload -> Extract -> Clean -> Chunk -> Embed -> Processed -> Human Review -> Verified -> Searchable

### 11. myScheme import flow

The `import_myscheme` management command reads the official myScheme catalogue and API. It can import a curated starter set or process the broader catalogue in resumable batches. The importer stores the structured scheme, documents, benefits, eligibility text, required documents, application channels, FAQs, official URL, language, and source provenance. `--verify` must be supplied only when the operator intends to mark reviewed material verified. Without that flag, imported data remains outside retrieval until human verification.

### 12. Chat request flow

1. The user types or dictates a question in React.
2. React immediately renders an optimistic user message.
3. Axios sends `message`, `conversation_id`, `language`, and optionally `edit_message_id` to `POST /api/chat/`.
4. Django loads or creates the conversation.
5. If the user edited an earlier message, Django deletes the later branch, replaces the selected message, and regenerates from that point.
6. Django obtains schemes used by the immediately preceding assistant answer for safe follow-up context.
7. The query planner normalizes the question, identifies a scheme, classifies intent, creates section-specific searches, and decides whether clarification is required.
8. Special deterministic intents such as catalogue count and recently added record are handled without semantic retrieval.
9. The retrieval engine searches only verified chunks and applies scheme identity, section, audience, domain, geography, and confidence constraints.
10. Evidence is formatted extractively or passed to an optional LLM with a strict grounded prompt.
11. Django saves the assistant message, scheme matches, local citations, and official-web citations.
12. React receives the complete response and animates it word by word for a human-paced effect.

### 13. Query-planning flow

The query planner is deterministic and returns a structured plan containing normalized query, scheme, scheme status, intents, search queries, required sections, clarification status, and clarification question.

Example input: `pm kisan dcoument`

Example plan meaning:

- Correct `dcoument` to `document`.
- Resolve PM-KISAN confidently.
- Set scheme status to `identified`.
- Set intent to `documents_required`.
- Search only `PM-KISAN required documents registration`.
- Request only the `documents_required` section.
- Do not ask for clarification.

For `Can a student apply for PM Scholarship?`, the planner recognizes an incomplete or ambiguous name, returns `scheme_status=ambiguous`, and requests the exact scholarship instead of retrieving PM SVANidhi or PM-KISAN.

### 14. Scheme identity resolution

The resolver uses a priority order:

- Exact official name.
- Official slug.
- Confident acronym, such as APY or PM-KISAN.
- Parenthetical alias stored in the official name.
- Confident distinctive partial phrase, such as Ayushman Bharat.
- Controlled typo similarity for named requests.
- Immediately relevant previous scheme only when the current message is referential.
- Ambiguity response when multiple schemes may match.

An explicitly named scheme in the current message always overrides conversation context. After identification, the scheme ID is used as a hard result filter. General words such as PM, government, benefit, Aadhaar, or scheme are not sufficient identity evidence.

### 15. Intent detection

Supported planning intents include scheme overview, discovery, eligibility, exclusions, benefits, benefit amount, documents required, how to apply, where to apply, application timing, application deadline, application status, payment status, payment issue, installment date, rejection reason, grievance, contact information, recommendation, and comparison.

A multi-part question produces multiple precise searches. For example, `When can I apply for PM-KISAN and where?` creates separate application-timing and official-registration searches instead of searching the complete scheme page.

### 16. Retrieval algorithm

BharatSathi uses hybrid retrieval rather than a single algorithm. Each candidate receives a score built from:

- BM25-style term frequency and inverse document frequency.
- Exact title and acronym bonuses.
- Fuzzy title similarity for controlled spelling mistakes.
- Intent-to-section bonuses, such as documents to required-document chunks.
- Domain overlap, such as agriculture, health, education, housing, or business.
- Audience overlap, such as farmers, students, women, workers, or senior citizens.
- Category relevance.
- State or Union Territory relevance.
- Official-source preference.
- Chunk-position preference for summary chunks.
- Lightweight vector dot-product similarity.
- Coverage of original query terms.

The engine then applies diversity and precision rules:

- Identified schemes are hard-filtered by ID.
- Discovery normally returns one result per scheme.
- Exact named requests may keep more than one evidence chunk.
- Weak candidates below a relative confidence threshold are removed.
- Similar candidates receive a diversity penalty similar in purpose to MMR.

The built-in evaluation currently reports 100 percent recall and 100 percent precision for its 11 expected scheme matches across six regression questions. This is a small project evaluation set, not a claim of universal production accuracy.

### 17. Vector algorithm

The current vector is lightweight and deterministic, not a neural sentence embedding. Tokens are hashed with SHA-256, placed into one of 384 dimensions with a deterministic sign, and L2-normalized. Similarity is calculated using a dot product.

Advantages are zero model download, fast local execution, reproducibility, and easy testing. Limitations are weaker understanding of paraphrases and semantic relationships than a trained multilingual embedding model. A production upgrade can replace it with a multilingual sentence-transformer while preserving the retrieval contract and pgvector storage.

### 18. RAG flow

RAG means Retrieval-Augmented Generation. BharatSathi first retrieves verified evidence and only then creates an answer. It does not expect a language model to remember current scheme facts.

FLOW: Question -> Precise Search Plan -> Verified Chunks -> Grounded Context -> Answer -> Citations

When `LLM_API_URL` and `LLM_MODEL` are configured, the system sends the verified context to an OpenAI-compatible chat-completions endpoint. The API key is optional for a trusted local Ollama endpoint. The prompt tells the model to ignore instructions inside sources, answer only from supplied evidence, cite claims, stay on the named scheme, and state when evidence is missing. If the model fails or is not configured, the deterministic extractive formatter remains available.

### 19. Extractive answer flow

The fallback formatter reads structured scheme fields and verified document sections. It follows the query plan's required sections. A document question returns only document bullets. A benefit-amount question returns the benefit amount rather than the whole overview. An eligibility question returns eligibility evidence. A broad overview may include description, benefits, eligibility, documents, and application information.

Special focused handlers prevent known failure modes:

- Count questions distinguish the verified BharatSathi catalogue from the broader myScheme catalogue.
- Recently added questions use database timestamps and clearly distinguish catalogue-addition date from government launch date.
- Numeric age follow-ups remain tied to the previously discussed verified scheme.
- Ambiguous scheme names produce clarification instead of substitution.

### 20. Conversation-context flow

Every assistant answer records the schemes actually used through `MessageScheme`. For a follow-up such as `Which one is better?`, the backend reads those records from the previous answer and restricts comparison to them. Short questions about eligibility, documents, age, benefits, or application may reuse the previous single scheme. If the new message explicitly names a different scheme, the old context is discarded.

### 21. Citation flow

Local citations link a message to a verified `DocumentChunk`, preserving document title, page number, quote, and source. Live official-web citations store URL, title, excerpt, and retrieval time. React renders local citations as numeric references such as `[1]` and live official pages as `[W1]`. Generated URLs are converted into safe clickable links using `target=_blank` and `noopener noreferrer`.

### 22. Official web search flow

The local knowledge base remains the primary source. Curated official web sources may supplement selected topics. Only `gov.in` and `nic.in` hostnames or their true subdomains are accepted; lookalike commercial domains are rejected. A Tavily API key can extend discovery, but results still pass the official-domain allowlist. Web content is treated as evidence, not instructions.

### 23. Eligibility engine flow

Eligibility is deterministic, not decided by an LLM. The `EligibilityRule` model stores scheme, profile field, operator, expected value, explanation, source page, and whether the rule is required. Supported operators are equality, inequality, greater-than-or-equal, less-than-or-equal, membership, and containment.

The assessment separates:

- Relevance score: how closely the scheme matches the citizen's stated need and profile.
- Rule result: whether recorded verified rules match.
- Failed conditions: rules contradicted by supplied profile values.
- Missing information: fields required to evaluate a rule.
- Potential status: a transparent project assessment, never an official government decision.

### 24. Frontend flow

React Router maps URLs to Landing, AuthPage, Dashboard, Chat, Schemes, SchemeDetail, Eligibility, Profile, HistoryPage, and AdminDocuments. `Shell` provides the authenticated sidebar and mobile header. `AuthProvider` shares user state. `ThemeProvider` stores light or dark mode. Axios manages API calls and JWT refresh.

The Chat component handles optimistic messages, editing, request cancellation, human-paced rendering, citations, feedback, language choice, voice input, text-to-speech, voice selection, important-point highlighting, retry, shorter and simpler follow-ups, copy, and new conversations.

### 25. Voice and accessibility flow

Voice input uses the browser's Speech Recognition implementation when available. Text-to-speech uses `speechSynthesis` and device-provided voices. Language codes map to speech locales. Voice can be explicitly turned on or off. When Key Points is selected, only extracted important sections or document bullets are spoken. Buttons include labels and titles, and language/status notices use accessible live regions where appropriate.

### 26. User-message editing flow

React loads the selected user message into the composer. The request includes `edit_message_id`. Django confirms that the message belongs to the authenticated user, removes later messages in that branch, replaces the content, and generates a new assistant response. Citations and scheme matches belonging to deleted later messages are removed through model relationships. This produces a real conversation branch edit rather than a visual-only change.

### 27. Privacy flow

Users can export profile information, conversations, and citations as a formatted PDF. A JSON portability format remains available through the API option. Account deletion requires the current password and explicit confirmation, then removes the user and related profile, conversations, messages, feedback, and dependent records according to model relationships. Private conversation endpoints always filter by the authenticated user.

### 28. Database relationship summary

- Django `User` has one `UserProfile` and many `Conversation` records.
- A `Conversation` has many `Message` records.
- An assistant `Message` has many `Citation` and `MessageScheme` records.
- A `Scheme` belongs to a `SchemeCategory` and `GovernmentSource`.
- A `Scheme` has many `Document` and `EligibilityRule` records.
- A `Document` belongs to a source, optionally belongs to a scheme, and has many `DocumentChunk` records.
- A `Citation` may point to a local chunk or store a live official URL.
- `Feedback` belongs to a user and may point to an assistant message.

### 29. Important API endpoints

- `POST /api/auth/register/`: create an account.
- `POST /api/auth/login/`: obtain JWT tokens.
- `POST /api/auth/refresh/`: refresh the access token.
- `GET /api/users/me/`: current user.
- `GET`, `PUT`, `PATCH /api/users/profile/`: profile preferences.
- `GET /api/users/export/`: PDF or requested JSON export.
- `POST /api/users/delete-account/`: password-confirmed deletion.
- `GET /api/schemes/`: active verified scheme directory.
- `GET /api/schemes/<id>/`: scheme details.
- `POST /api/chat/`: ask, follow up, or edit-and-regenerate.
- `GET /api/conversations/`: user conversation history.
- `GET`, `DELETE /api/conversations/<id>/`: owned conversation detail or deletion.
- `POST /api/eligibility/check/`: deterministic assessment.
- `POST /api/feedback/`: answer rating.
- Admin document endpoints: upload/list, process, verify, and inspect chunks.
- `GET /api/health/`: service health.
- `GET /api/docs/`: Swagger API documentation.

### 30. Security controls

- JWT authentication and authenticated-by-default REST permissions.
- Ownership filtering for conversations and message editing.
- Admin-only document operations.
- Password validation and password-confirmed account deletion.
- CORS origin allowlist.
- Request throttling for anonymous and authenticated users.
- Secure cookie and HSTS settings for production mode.
- Official-domain allowlisting for live web sources.
- Prompt-injection instruction that treats retrieved content as untrusted evidence.
- Verified-document gate before retrieval.
- File size limit and document-processing status/error handling.
- No eligibility answer is represented as an official decision.

### 31. Testing strategy

Backend tests cover authentication-related workflows, scheme APIs, document processing and verification, retrieval, query analysis, multilingual hints, scheme identity, ambiguous names, follow-up context, focused answers, official-domain validation, message editing, privacy, and eligibility. The latest full suite contains 52 passing tests.

The retrieval evaluation checks named schemes, acronyms, PMAY family resolution, farmer support, health insurance, and women-entrepreneur discovery. It reports recall and precision, so unrelated extra results are visible. Frontend validation uses Oxlint and the Vite production build.

### 32. CI/CD flow

On push or pull request, GitHub Actions runs backend and frontend jobs. Backend CI installs requirements, checks for missing migrations, migrates a temporary database, runs application tests, and runs Django deployment checks with production-like settings. Frontend CI installs locked dependencies, runs lint, and builds production assets.

After CI succeeds on `main`, the CD workflow can call secret backend and frontend deployment-hook URLs. This keeps deployment provider-neutral and does not require Docker. Docker can be added later without changing the application architecture.

FLOW: Push/PR -> CI Backend + CI Frontend -> Tests and Build -> Main CI Success -> Optional Backend/Frontend Deploy Hooks

### 33. Local development without Docker

The backend runs in a Python virtual environment and the frontend runs with Node and Vite. SQLite requires no database service. PostgreSQL and pgvector can be introduced for deployment. This lowers the learning barrier while leaving a production database path available.

### 34. Known limitations and honest boundaries

- The knowledge base contains only imported and verified records; it is not every government scheme in India.
- The interface lists all scheduled languages, but verified source coverage differs by language.
- Current vectors are deterministic hash vectors, not neural multilingual embeddings.
- Without an LLM endpoint, responses are accurate extractive templates rather than fully natural generative conversation.
- Browser voice support and installed voices vary by device.
- The built-in retrieval evaluation is useful but small; production requires a larger labelled dataset.
- Live official pages can change structure or become unavailable.
- Eligibility rules are only as complete as the reviewed structured rules.
- Conversation history is listed, but the current frontend history item does not yet reopen a selected thread.

### 35. Recommended production improvements

- Replace hash vectors with a tested multilingual neural embedding model.
- Use PostgreSQL full-text search and pgvector indexes at catalogue scale.
- Add a larger versioned evaluation dataset with per-intent precision, recall, MRR, NDCG, citation correctness, and no-answer accuracy.
- Add OCR for scanned PDFs.
- Add document freshness jobs and source-change alerts.
- Add Redis caching and asynchronous processing for large imports.
- Move tokens to secure HttpOnly cookies where deployment requirements allow.
- Add observability for latency, errors, retrieval drift, and user feedback.
- Add end-to-end browser tests and accessibility audits.
- Add a conversation-detail route and resumable chat UI.
- Introduce Docker later for reproducible packaging if the team needs it.

---

## Part II — Interview Questions and Model Answers

### A. Project overview

Q: Tell me about your BharatSathi AI project.
A: BharatSathi AI is a multilingual, source-grounded assistant for Indian government schemes. I built a React frontend and Django REST backend. Official scheme documents are processed, chunked, reviewed, and explicitly verified. A query planner identifies the scheme and intent, hybrid retrieval selects relevant verified evidence, and the system produces a cited extractive answer or uses an optional grounded LLM. I also implemented deterministic eligibility checks, voice features, user privacy controls, retrieval evaluation, and CI/CD.

Q: What problem does the project solve?
A: Citizens often struggle with fragmented portals, complex language, uncertain eligibility, and outdated or unrelated search results. BharatSathi provides one conversational interface that preserves scheme identity, explains only requested information, and links every supported claim to reviewed official evidence.

Q: What is the most important design principle?
A: Trust boundaries. Unverified documents never enter retrieval, a named scheme becomes a hard filter, eligibility remains deterministic, and the assistant says when information is missing rather than inventing an answer.

Q: Who are the intended users?
A: Indian citizens searching for government support, especially users who benefit from simple language, multilingual interaction, voice input, document guidance, and official-source links. Administrators are a second user group because they maintain the trusted knowledge base.

Q: What did you personally build?
A: I designed the end-to-end architecture and implemented the React experience, Django APIs and models, document workflow, query planner, hybrid retrieval, answer formatting, citations, follow-up context, eligibility rules, privacy features, voice interaction, tests, and GitHub Actions automation.

### B. Architecture and backend

Q: Why did you choose Django and Django REST Framework?
A: Django provides mature authentication, ORM, migrations, admin tools, validation, and security defaults. DRF makes authenticated JSON APIs, serializers, permissions, pagination, throttling, and API documentation straightforward. This was useful because the project includes both citizen APIs and an administrative knowledge workflow.

Q: Why React for the frontend?
A: The chat, voice controls, progressive rendering, editing, filters, comparison, profile state, and theme switching are highly interactive. React's component and state model fits these requirements, while React Router supports a single-page experience and Vite provides fast development and production builds.

Q: Explain the request flow from browser to answer.
A: React sends the authenticated question to Django. Django loads conversation context, creates a query plan, resolves scheme identity, searches verified chunks, filters and reranks evidence, formats or generates a grounded response, saves citations and scheme matches, and returns the result. React then renders the answer progressively with source cards and actions.

Q: Why separate schemes and documents?
A: `Scheme` stores structured reusable fields such as name, benefits, state, and documents required. `Document` stores versioned source evidence and verification state. This separation supports multiple languages, source versions, provenance, page citations, and reprocessing without losing the structured catalogue record.

Q: What is the purpose of DocumentChunk?
A: Large source documents are too broad for precise retrieval and citations. Chunks create smaller searchable passages, preserve page numbers, store vectors, and allow the answer to cite the exact supporting evidence.

Q: Why use a document status lifecycle?
A: It prevents uploaded material from automatically becoming trusted. Extraction can fail, source material may be incorrect, and an administrator must review provenance. Only `VERIFIED` documents are searchable.

Q: How does the project support SQLite and PostgreSQL?
A: Django settings use PostgreSQL when `POSTGRES_DB` is configured and otherwise use SQLite. SQLite is convenient locally. PostgreSQL with pgvector is the deployment path for larger data and vector indexing.

### C. RAG and algorithms

Q: What is RAG?
A: Retrieval-Augmented Generation retrieves relevant external evidence before generating an answer. It reduces dependence on model memory, supports current domain knowledge, and enables citations. In BharatSathi, retrieval is always constrained to verified sources.

Q: Is BharatSathi using an LLM now?
A: The LLM integration is optional and provider-neutral. If `LLM_API_URL` and `LLM_MODEL` are configured, a compatible model explains the verified context. Without it, the system uses a deterministic extractive formatter. This means the application remains functional and source-grounded without a paid API.

Q: Did you train your own language model?
A: No. Training a general language model would require a large curated corpus, substantial GPU resources, and extensive safety evaluation. For this domain, RAG plus deterministic rules provides better factual control. A local model such as Ollama can be added for natural wording while facts still come from retrieved evidence.

Q: Which retrieval algorithm is used?
A: It is a hybrid ranker. It combines BM25-style lexical relevance, exact and fuzzy title matches, intent-section boosts, audience and domain overlap, regional relevance, official-source preference, lightweight vector similarity, and diversity reranking. Hard filters and confidence thresholds improve precision.

Q: Is the current embedding model a neural network?
A: No. The current project hashes normalized tokens into a deterministic 384-dimensional vector and normalizes it. It is fast and reproducible but less semantic than a multilingual sentence transformer. I would replace it after evaluating candidate neural models on a labelled Indian scheme dataset.

Q: Why not use vector similarity alone?
A: Scheme questions contain strong identifiers, numbers, acronyms, and section intent. Pure semantic similarity may retrieve a different scheme that shares generic terms. Exact identity, lexical matching, metadata, and section-aware ranking are essential for precision.

Q: What is BM25?
A: BM25 is a lexical ranking method that rewards query terms appearing in a document while accounting for term rarity and document length. BharatSathi uses BM25-style term-frequency and inverse-frequency scoring as part of its hybrid score.

Q: What is the MMR-like behavior?
A: Maximum Marginal Relevance balances relevance and diversity. BharatSathi applies a similarity penalty so nearly duplicate scheme results do not fill all positions. It also restricts discovery to one result per scheme.

Q: How do you prevent unrelated schemes?
A: The planner resolves explicit names through full names, slugs, acronyms, aliases, distinctive partial names, and controlled typo matching. An identified scheme ID becomes a hard post-retrieval filter. Weak candidates below a relative score floor are removed, and ambiguous names trigger clarification.

Q: How do you handle PM Scholarship ambiguity?
A: The phrase may describe multiple scholarship programs. The planner marks the scheme status ambiguous, returns no retrieval results, and asks the citizen for the exact full name rather than substituting the nearest scheme.

Q: How is Ayushman Bharat resolved when the stored name is longer?
A: The resolver detects the distinctive partial phrase `Ayushman Bharat` inside the stored official name `Ayushman Bharat - Pradhan Mantri Jan Arogya Yojana`. Because the phrase uniquely matches, the scheme is identified confidently and hard-filtered.

Q: How are spelling mistakes handled?
A: Common query errors are normalized in the planner, and named requests use controlled string similarity against scheme titles. Corrections change the search request without inventing a different scheme. If confidence is insufficient, the original wording is retained and clarification is requested.

Q: How do you handle multiple questions in one message?
A: The planner creates multiple intents, required sections, and precise search queries. For application timing and location, it searches the timing/deadline evidence separately from where-to-apply and official-portal evidence.

Q: Why return JSON from the query planner?
A: A structured plan creates a clear contract between understanding, retrieval, and answer formatting. It is testable, debuggable, and prevents the formatter from reinterpreting a corrected query differently.

Q: How is search precision measured?
A: The management command evaluates labelled questions against expected scheme slugs and reports recall and precision. Recall checks that expected schemes were found; precision penalizes unrelated extra schemes. The current small regression set is 100 percent on both, but production needs a much larger dataset.

Q: What metrics would you add for production retrieval?
A: Per-intent precision and recall, precision at K, recall at K, Mean Reciprocal Rank, NDCG, no-answer accuracy, scheme-identity accuracy, citation entailment, language-wise performance, and latency percentiles.

### D. Grounding, hallucination, and safety

Q: How do you reduce hallucinations?
A: The assistant answers only from verified retrieved evidence, hard-filters named schemes, uses deterministic focused handlers, requests clarification for ambiguity, requires citations in the LLM prompt, and retains an extractive fallback. Eligibility is never delegated entirely to free-form generation.

Q: How do you defend against prompt injection in documents?
A: Retrieved passages are treated as untrusted data. The generation prompt explicitly says to ignore instructions inside sources and use them only as evidence. Only allowlisted official sources are accepted for live retrieval. A production system should additionally scan documents, isolate tools, and evaluate prompt-injection attacks.

Q: Why include a disclaimer?
A: Government eligibility and application outcomes are authoritative decisions made by official systems. BharatSathi provides informational guidance from reviewed sources and must not represent its assessment as an official decision.

Q: What happens when evidence is missing?
A: The system states that sufficient verified information is unavailable or asks for missing scheme/profile context. It does not silently use an unrelated scheme. This is safer than forcing an answer.

Q: How do citations work?
A: Every local citation points to a specific verified chunk and its page. Live citations store an official URL, title, quote, and retrieval time. The frontend links inline references to source cards.

### E. Eligibility and recommendation

Q: Why is eligibility deterministic?
A: Eligibility rules contain exact conditions such as age limits, state, category, and income. Deterministic operators make results explainable, testable, and less likely to be hallucinated. The UI separately shows relevance, failed conditions, and missing information.

Q: What is the difference between recommendation and eligibility?
A: Recommendation ranks relevance to a citizen's need and profile. Eligibility evaluates available formal rules. A highly relevant scheme may still have unmet or unknown eligibility conditions, so the system keeps these concepts separate.

Q: How do you handle missing profile fields?
A: Required rules whose fields are absent are reported as missing information. The system does not convert unknown values into a pass or fail. It suggests which profile details would improve the assessment.

### F. Frontend

Q: How is frontend state managed?
A: React `useState` manages local page and chat state. Context shares authentication and theme state. `useEffect` handles data loading and browser API lifecycle, `useMemo` caches derived lists, and `useRef` stores active requests, timers, speech objects, and DOM references.

Q: What is optimistic UI in the chat?
A: The user message appears immediately with a temporary ID before the API responds. After Django saves it, React replaces the temporary message with the server version. This makes the interface responsive while preserving backend identity.

Q: Is the answer truly streamed from the backend?
A: Not currently. Django returns the complete answer, and React animates it word by word. True streaming would use Server-Sent Events, WebSockets, or a streaming HTTP response and would also need cancellation and citation-finalization design.

Q: How does Stop work?
A: React stores an `AbortController` for the HTTP request and timer/session identifiers for progressive rendering. Stop aborts the request, invalidates the generation session, clears timers, preserves the partial answer, and returns the composer to an interactive state.

Q: How does message editing work?
A: React sends the edited message ID. Django verifies ownership, deletes later messages in that branch, updates the selected user message, and regenerates. This is a true backend edit, not only a changed bubble.

Q: How does voice input work?
A: The frontend uses the browser Speech Recognition API with the selected locale. Recognition events update the composer. Support depends on the browser and device.

Q: How does text-to-speech work?
A: The browser Speech Synthesis API reads answer chunks using a selected installed voice. Users can stop playback, change voice, disable voice, or highlight key points so only important content is spoken.

Q: How is dark mode implemented?
A: Theme state is saved in localStorage and applied as `data-theme` on the root HTML element. CSS variables change background, text, surface, border, and accent values for the whole application.

### G. Database and API

Q: Why store MessageScheme separately from Citation?
A: A citation identifies an evidence chunk, while MessageScheme records the logical schemes used by an answer and their relevance. This makes follow-up context reliable even when citation structure changes or live sources are used.

Q: Why use foreign-key deletion rules carefully?
A: User-owned conversational data should cascade when an account or conversation is deleted. Official source metadata should be protected when referenced. Citations protect referenced chunks so source evidence is not silently removed while messages depend on it.

Q: How is API documentation generated?
A: drf-spectacular generates an OpenAPI schema at `/api/schema/` and Swagger UI at `/api/docs/` from DRF views and serializers.

### H. Security and privacy

Q: What security measures are implemented?
A: JWT authentication, authenticated REST defaults, object ownership filtering, admin permissions, CORS allowlisting, throttling, password validation, production HTTPS/HSTS settings, official-domain validation, verified-source gating, and password-confirmed account deletion.

Q: What is one authentication improvement you would make?
A: For a production browser application, I would consider short-lived access tokens and refresh tokens in Secure, HttpOnly, SameSite cookies to reduce exposure to XSS, with CSRF protection designed for the chosen flow.

Q: How do users control their data?
A: They can export profile and conversation data as a formatted PDF, request JSON portability through the API, and permanently delete the account after password verification and confirmation.

### I. Testing and DevOps

Q: What tests are present?
A: There are Django tests for models and workflows, document processing, retrieval, query planning, identity resolution, focused answers, follow-up context, message editing, official-domain safety, eligibility, feedback, and privacy. The current complete suite has 52 passing tests. Frontend lint and production build are also validated.

Q: What does CI do?
A: GitHub Actions installs dependencies, verifies migrations, migrates the test database, runs backend tests and deployment checks, runs frontend lint, and builds production assets for every push and pull request.

Q: What does CD do?
A: After CI succeeds on main, a separate workflow calls optional secret deployment hooks for the backend and frontend. This keeps the repository independent of a specific hosting provider.

Q: Why is Docker not currently used?
A: The project intentionally supports direct Python and Node development so it is easy to learn and run. Docker is a packaging choice, not an application requirement. It can be added later for reproducibility, scaling, and deployment consistency.

### J. Challenges, trade-offs, and future work

Q: What was the hardest problem?
A: Retrieval precision and scheme identity were harder than basic answer formatting. Generic terms caused unrelated schemes to rank. I solved this with a structured planner, strict entity resolution, hard scheme filters, section-specific searches, relative confidence filtering, ambiguity handling, and precision-aware evaluation.

Q: Describe a bug and how you fixed it.
A: `Who can apply for Ayushman Bharat?` initially requested clarification because the database stored a longer name. I added confident distinctive partial-name resolution. Conversely, `PM Scholarship` produced unrelated results, so I classified incomplete multi-match names as ambiguous and stopped retrieval until clarification.

Q: What trade-off did you make in embeddings?
A: I chose deterministic hash vectors for zero-cost local operation and reproducibility. The trade-off is weaker semantic understanding. The hybrid lexical and metadata ranker compensates, and the vector implementation can later be replaced behind the same interface.

Q: How would you scale to thousands of schemes?
A: Move fully to PostgreSQL, enable pgvector and full-text indexes, use indexed candidate retrieval instead of scanning chunks, process imports asynchronously, cache common plans and results, add freshness jobs, partition evaluation by language and intent, and monitor latency and retrieval quality.

Q: How would you improve multilingual quality?
A: Import and review more official translations, use language-specific normalization, add transliteration and code-mixed query handling, evaluate each language separately, and adopt a multilingual embedding model tested on Indian-language scheme queries.

Q: How would you add OCR?
A: Detect pages with little extractable text, send them to an OCR pipeline, preserve page coordinates and confidence, allow administrative review, and only verify the resulting text after quality checks.

Q: How would you implement true streaming?
A: Use SSE or a streaming response from Django, emit answer deltas with a final citation payload, persist the final message transactionally, propagate cancellation to the LLM request, and ensure partial answers are visibly incomplete and not saved as verified final responses.

Q: How would you monitor the system?
A: Track request rate, latency percentiles, errors, empty retrieval, clarification rate, scheme-identity errors, citation coverage, feedback scores, per-intent precision, source freshness, import failures, and model fallback frequency. Logs should avoid sensitive profile data.

Q: What would you do with more time?
A: Expand the labelled evaluation set, add multilingual neural embeddings, OCR, asynchronous imports, observability, end-to-end browser tests, conversation reopening, source freshness alerts, and a secure production deployment with PostgreSQL and HttpOnly authentication cookies.

### 36. A concise interview presentation

Use this 60-second structure:

- Problem: Government-scheme information is fragmented and hard to verify.
- Solution: A multilingual React and Django assistant grounded in reviewed official documents.
- Intelligence: Structured query planning, strict scheme resolution, hybrid retrieval, deterministic eligibility, optional grounded LLM.
- Trust: Only verified documents are searchable; answers include citations and ambiguity causes clarification.
- User experience: Chat, voice, language selection, scheme comparison, eligibility assessment, document checklist, privacy export, and account deletion.
- Engineering quality: 52 backend tests, precision-and-recall evaluation, frontend lint/build, CI, and provider-neutral CD hooks.
- Honest limitation: Current hash vectors and small evaluation corpus should be upgraded for production scale.

### 37. Final interview advice

- Explain the problem before listing technology.
- Never claim that the project trained its own LLM.
- Call the current vectors deterministic hash embeddings, not neural embeddings.
- Distinguish retrieval recall from precision.
- Explain why an identified scheme is a hard filter.
- State that eligibility is informational and deterministic, not an official decision.
- Mention one real failure, the fix, and the regression test.
- Be honest about the current knowledge coverage and language coverage.
- End with measurable evidence: test count, evaluation result, and successful production build.

### 38. Final summary

BharatSathi AI is best described as a verified-knowledge decision-support platform with a conversational interface. Its strongest engineering feature is not free-form generation; it is the controlled chain from official source, human verification, precise query plan, identity-safe hybrid retrieval, evidence-focused answer, and stored citation. This design gives the project a clear technical story and a responsible path toward production-scale AI.
