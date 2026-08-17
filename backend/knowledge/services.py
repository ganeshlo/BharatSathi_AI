import hashlib, math, re
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from pathlib import Path
from django.db.models import Q
from pypdf import PdfReader
from .models import DocumentChunk
from .query_analysis import analyze_query

DIMENSIONS = 384
STOPWORDS = {"a", "an", "and", "are", "available", "can", "do", "does", "for", "how", "i", "in", "is", "me",
             "my", "of", "on", "or", "the", "to", "what", "which", "with"}
MULTILINGUAL_HINTS = {
    "ರೈತ": ["farmer", "agriculture", "kisan"], "ಕೃಷಿ": ["farmer", "agriculture", "kisan"],
    "ವಿದ್ಯಾರ್ಥ": ["student", "education", "scholarship"], "ಶಿಕ್ಷಣ": ["education", "scholarship"],
    "ಆರೋಗ್ಯ": ["health", "insurance"], "ಮಹಿಳ": ["woman", "women"],
    "ವಸತಿ": ["housing", "awas"], "ಮನೆ": ["housing", "awas"], "ಸಾಲ": ["loan", "credit"],
    "किसान": ["farmer", "agriculture", "kisan"], "कृषि": ["farmer", "agriculture"],
    "छात्र": ["student", "education", "scholarship"], "शिक्षा": ["education", "scholarship"],
    "महिला": ["woman", "women"], "स्वास्थ्य": ["health", "insurance"], "आवास": ["housing", "awas"], "ऋण": ["loan", "credit"],
    "কৃষক": ["farmer", "agriculture", "kisan"], "ছাত্র": ["student", "education", "scholarship"], "মহিলা": ["woman", "women"], "স্বাস্থ্য": ["health", "insurance"],
    "ખેડૂત": ["farmer", "agriculture", "kisan"], "વિદ્યાર્થી": ["student", "education", "scholarship"], "મહિલા": ["woman", "women"],
    "കർഷക": ["farmer", "agriculture", "kisan"], "വിദ്യാർത്ഥ": ["student", "education", "scholarship"], "സ്ത്രീ": ["woman", "women"],
    "शेतकरी": ["farmer", "agriculture", "kisan"], "विद्यार्थी": ["student", "education", "scholarship"],
    "କୃଷକ": ["farmer", "agriculture", "kisan"], "ଛାତ୍ର": ["student", "education", "scholarship"], "ମହିଳା": ["woman", "women"],
    "ਕਿਸਾਨ": ["farmer", "agriculture", "kisan"], "ਵਿਦਿਆਰਥੀ": ["student", "education", "scholarship"], "ਮਹਿਲਾ": ["woman", "women"],
    "விவசாய": ["farmer", "agriculture", "kisan"], "மாணவ": ["student", "education", "scholarship"], "பெண்": ["woman", "women"],
    "రైతు": ["farmer", "agriculture", "kisan"], "విద్యార్థ": ["student", "education", "scholarship"], "మహిళ": ["woman", "women"],
    "کسان": ["farmer", "agriculture", "kisan"], "طالب علم": ["student", "education", "scholarship"], "خاتون": ["woman", "women"],
}
NAMED_REQUEST_PATTERN = re.compile(
    r"^(?:please\s+)?(?:tell me about|explain|details (?:of|about)|information (?:on|about)|what is)\s+(.+)$",
    flags=re.I,
)
GENERIC_REQUEST_HEADS = {"scheme", "schemes", "government scheme", "government schemes", "eligibility", "benefit", "benefits", "support"}

def tokens(text):
    result = []
    for token in re.findall(r"[\w\u0600-\u06FF\u0900-\u0D7F\u1C50-\u1C7F]+", text.lower()):
        if token in STOPWORDS or len(token) < 2:
            continue
        if len(token) > 4 and token.endswith("ies"): token = token[:-3] + "y"
        elif len(token) > 4 and token.endswith("s"): token = token[:-1]
        result.append(token)
    return result


def normalized_name(value):
    value = re.sub(r"[^\w\u0600-\u06ff\u0900-\u0d7f\u1c50-\u1c7f]+", " ", str(value or "").casefold())
    return re.sub(r"\s+", " ", value).strip()


def resolve_explicit_scheme_ids(query, schemes):
    """Return confidently named scheme IDs and whether a specific-name request was attempted."""
    normalized = normalized_name(query)
    padded = f" {normalized} "
    request_match = NAMED_REQUEST_PATTERN.match(str(query or "").strip())
    candidate_name = normalized_name(request_match.group(1)) if request_match else ""
    candidate_name = re.sub(r"^\d+\s*", "", candidate_name).strip()
    attempted_named_request = bool(
        candidate_name
        and not any(candidate_name == head or candidate_name.startswith(f"{head} for ") for head in GENERIC_REQUEST_HEADS)
    )
    scores = {}
    ignored_title_terms = {"scheme", "yojana", "pradhan", "mantri", "government", "india", "programme", "program"}
    for scheme in schemes:
        name = normalized_name(scheme.name)
        slug = normalized_name(scheme.slug)
        words = re.findall(r"[A-Za-z0-9]+", scheme.name)
        acronym = "".join(word[0] for word in words if word).casefold()
        parenthetical = {normalized_name(item) for item in re.findall(r"\(([^)]+)\)", scheme.name)}
        score = 0
        if name and f" {name} " in padded:
            score = 100
        if slug and len(slug.replace(" ", "")) >= 3 and f" {slug} " in padded:
            score = max(score, 98)
        if acronym and len(acronym) >= 3 and f" {acronym} " in padded:
            score = max(score, 97)
        if any(alias and len(alias.replace(" ", "")) >= 3 and f" {alias} " in padded for alias in parenthetical):
            score = max(score, 99)
        slug_parts = scheme.slug.casefold().split("-")
        if len(slug_parts) > 1 and slug_parts[0].startswith("pm") and f" {slug_parts[0]} " in padded:
            score = max(score, 94)
        distinctive = [term for term in tokens(name) if term not in ignored_title_terms and len(term) > 2]
        query_terms = set(tokens(normalized))
        if distinctive and all(term in query_terms for term in distinctive):
            score = max(score, 90 if len(distinctive) > 1 else 86)
        if attempted_named_request and candidate_name:
            similarity = SequenceMatcher(None, candidate_name, name).ratio()
            if similarity >= .80:
                score = max(score, 70 + similarity * 20)
        if score:
            scores[scheme.id] = score
    if not scores:
        return set(), attempted_named_request
    best = max(scores.values())
    return {scheme_id for scheme_id, score in scores.items() if score >= best - 3}, attempted_named_request

def embed_text(text):
    vector = [0.0] * DIMENSIONS
    for token in tokens(text):
        digest = hashlib.sha256(token.encode()).digest()
        index = int.from_bytes(digest[:4], "big") % DIMENSIONS
        vector[index] += -1.0 if digest[4] % 2 else 1.0
    norm = math.sqrt(sum(x*x for x in vector)) or 1.0
    return [x / norm for x in vector]

def extract_pages(path):
    if Path(path).suffix.lower() != ".pdf":
        return [(1, Path(path).read_text(encoding="utf-8"))]
    reader = PdfReader(path)
    return [(i + 1, page.extract_text() or "") for i, page in enumerate(reader.pages)]

def split_text(text, size=900, overlap=150):
    clean = re.sub(r"\s+", " ", text).strip()
    if not clean: return []
    chunks, start = [], 0
    while start < len(clean):
        end = min(len(clean), start + size)
        if end < len(clean):
            boundary = clean.rfind(". ", start, end)
            if boundary > start + size // 2: end = boundary + 1
        chunks.append(clean[start:end].strip())
        if end == len(clean): break
        start = max(start + 1, end - overlap)
    return chunks

def process_document(document):
    document.status, document.processing_error = "PROCESSING", ""
    document.save(update_fields=["status", "processing_error", "updated_at"])
    try:
        digest = hashlib.sha256()
        with open(document.file.path, "rb") as stream:
            for block in iter(lambda: stream.read(65536), b""): digest.update(block)
        document.checksum = digest.hexdigest()
        document.chunks.all().delete()
        index = 0
        for page_number, page in extract_pages(document.file.path):
            for content in split_text(page):
                DocumentChunk.objects.create(document=document, chunk_index=index, page_number=page_number,
                    content=content, embedding=embed_text(content), metadata={"language": document.language, "version": document.version})
                index += 1
        if not index: raise ValueError("No readable text found. OCR may be required for this document.")
        document.status = "PROCESSED"
    except Exception as exc:
        document.status, document.processing_error = "FAILED", str(exc)[:2000]
    document.save(update_fields=["status", "processing_error", "checksum", "updated_at"])
    return document

def retrieve(query, limit=5, language=None):
    analysis = analyze_query(query, tokens, MULTILINGUAL_HINTS)
    weighted_terms = Counter(analysis.original_terms)
    for term in analysis.expanded_terms:
        weighted_terms[term] += .55
    if not weighted_terms:
        return []
    query_vector = embed_text(" ".join([*analysis.original_terms, *analysis.expanded_terms]))
    queryset = DocumentChunk.objects.filter(document__status="VERIFIED")
    if language:
        queryset = queryset.filter(document__language=language)
    # Keep the portable SQLite path useful while preventing an all-chunk scan as
    # the official catalog grows. PostgreSQL can replace this candidate stage with
    # native full-text/pgvector indexes without changing the ranking contract.
    if queryset.count() > 2000:
        candidate_filter = Q()
        high_signal = [term for term in dict.fromkeys([*analysis.original_terms, *analysis.expanded_terms]) if len(term) > 2][:8]
        for term in high_signal:
            candidate_filter |= Q(content__icontains=term) | Q(document__title__icontains=term)
            candidate_filter |= Q(document__scheme__name__icontains=term) | Q(document__scheme__summary__icontains=term)
            candidate_filter |= Q(document__scheme__slug__icontains=term)
        if candidate_filter:
            filtered = queryset.filter(candidate_filter).distinct()
            # A miss here can be a spelling error. Preserve a slower fallback so
            # uncommon or misspelled requests do not become false "no results".
            if filtered.exists():
                queryset = filtered[:5000]
    chunks = list(queryset.select_related("document", "document__source", "document__scheme", "document__scheme__category"))
    if not chunks:
        return []
    normalized = analysis.normalized
    original_term_set = set(analysis.original_terms)
    available_schemes = {chunk.document.scheme_id: chunk.document.scheme for chunk in chunks if chunk.document.scheme_id}
    explicit_scheme_ids, attempted_named_request = resolve_explicit_scheme_ids(query, available_schemes.values())
    if explicit_scheme_ids:
        chunks = [chunk for chunk in chunks if chunk.document.scheme_id in explicit_scheme_ids]
    elif attempted_named_request:
        return []
    exact_documents = {chunk.document_id for chunk in chunks} if explicit_scheme_ids else set()
    chunk_counts = {chunk.id: Counter(tokens(chunk.content)) for chunk in chunks}
    document_frequency = Counter(term for term in weighted_terms for counts in chunk_counts.values() if counts[term])
    average_length = sum(sum(counts.values()) for counts in chunk_counts.values()) / max(len(chunks), 1)
    scheme_analysis, category_analysis, scheme_terms = {}, {}, {}
    intent_sections = {"eligibility":"eligibility", "benefits":"benefit", "documents":"required document", "application":"application process"}

    def score(chunk):
        vector = list(chunk.embedding or [])
        semantic = sum(a*b for a, b in zip(query_vector, vector)) if vector else 0
        counts = chunk_counts[chunk.id]
        length = max(sum(counts.values()), 1)
        lexical = 0.0
        matched_original = set()
        for term, query_weight in weighted_terms.items():
            tf = counts[term]
            if not tf:
                continue
            inverse_frequency = math.log(1 + (len(chunks) - document_frequency[term] + .5) / (document_frequency[term] + .5))
            lexical += query_weight * inverse_frequency * (tf * 2.5) / (tf + 1.5 * (.28 + .72 * length / max(average_length, 1)))
            if term in original_term_set:
                matched_original.add(term)
        scheme = chunk.document.scheme
        title = scheme.name if scheme else chunk.document.title
        title_terms = set(tokens(f"{title} {scheme.slug if scheme else ''}"))
        title_matches = original_term_set & title_terms
        title_bonus = 2.8 * sum(weighted_terms[term] for term in title_matches)
        fuzzy_matches = {
            term for term in original_term_set if len(term) >= 5 and any(
                SequenceMatcher(None, term, candidate).ratio() >= .84 for candidate in title_terms if len(candidate) >= 5
            )
        }
        fuzzy_bonus = 1.15 * len(fuzzy_matches - title_matches)
        exact_bonus = 9.0 if chunk.document_id in exact_documents else 0.0
        searchable = chunk.content
        if scheme:
            searchable = f"{scheme.name} {scheme.summary} {scheme.benefits} {scheme.application_process} {scheme.category.name} {scheme.state}"
        if chunk.document_id not in scheme_analysis:
            scheme_analysis[chunk.document_id] = analyze_query(searchable, tokens)
            category_analysis[chunk.document_id] = analyze_query(scheme.category.name if scheme else "", tokens)
            scheme_terms[chunk.document_id] = set(tokens(searchable))
        metadata = scheme_analysis[chunk.document_id]
        primary = category_analysis[chunk.document_id]
        domain_bonus = 1.7 * len(analysis.domains & metadata.domains)
        audience_bonus = 2.1 * len(analysis.audiences & metadata.audiences)
        primary_bonus = 2.6 * len(analysis.domains & primary.domains) + 1.7 * len(analysis.audiences & primary.audiences)
        # Enterprise discovery commonly spans both the business and banking
        # taxonomies. Reward financial support without naming or privileging an
        # individual scheme.
        finance_for_business_bonus = 2.2 if (
            "business" in analysis.domains
            and "entrepreneurs" in analysis.audiences
            and "finance" in metadata.domains
        ) else 0.0
        facet_penalty = -3.5 if analysis.domains and not (analysis.domains & metadata.domains) else 0.0
        section_bonus = sum(1.6 for intent, heading in intent_sections.items() if intent in analysis.intents and heading in chunk.content.casefold())
        phrase_bonus = 1.4 if len(normalized) > 4 and normalized in searchable.casefold() else 0.0
        coverage = len(matched_original | title_matches) / max(len(original_term_set), 1)
        geography_bonus = 0.0
        if analysis.regions and scheme:
            state = (scheme.state or "").casefold()
            geography_bonus = 2.5 if any(region in state for region in analysis.regions) else (.35 if not state else -2.5)
        source_bonus = .35 if chunk.document.source.is_official else 0.0
        summary_bonus = .55 if chunk.chunk_index == 0 else 0.0
        total = lexical + title_bonus + fuzzy_bonus + exact_bonus + domain_bonus + audience_bonus + primary_bonus + finance_for_business_bonus + facet_penalty + section_bonus + phrase_bonus
        total += geography_bonus + source_bonus + summary_bonus + max(semantic, 0) * .45 + coverage * 1.8
        evidence = len(matched_original | title_matches | fuzzy_matches) + len(analysis.domains & metadata.domains) + len(analysis.audiences & metadata.audiences)
        return total, evidence

    candidates = sorted(((score(chunk), chunk) for chunk in chunks), key=lambda item: item[0][0], reverse=True)
    best_score = candidates[0][0][0] if candidates else 0.0
    # A strong top result should not be followed by merely related schemes.
    # Exact-name requests may keep additional chunks from the same scheme;
    # discovery requests require candidates to remain close to the best score.
    relative_floor = best_score * (.55 if explicit_scheme_ids else .85)
    selected, per_scheme = [], defaultdict(int)
    while candidates and len(selected) < limit:
        best_index, best_adjusted = None, float("-inf")
        for index, ((item_score, evidence), chunk) in enumerate(candidates):
            if item_score < max(1.0, relative_floor) or evidence == 0:
                continue
            scheme_key = chunk.document.scheme_id or f"document:{chunk.document_id}"
            per_scheme_limit = 2 if explicit_scheme_ids else 1
            if per_scheme[scheme_key] >= per_scheme_limit:
                continue
            terms = scheme_terms.get(chunk.document_id, set())
            similarity = max((len(terms & scheme_terms.get(chosen.document_id, set())) /
                              max(len(terms | scheme_terms.get(chosen.document_id, set())), 1) for _, chosen in selected), default=0)
            adjusted = item_score - (1.15 * similarity if analysis.discovery else .25 * similarity)
            if adjusted > best_adjusted:
                best_index, best_adjusted = index, adjusted
        if best_index is None:
            break
        (item_score, _), chunk = candidates.pop(best_index)
        selected.append((item_score, chunk))
        scheme_key = chunk.document.scheme_id or f"document:{chunk.document_id}"
        per_scheme[scheme_key] += 1
    return selected
