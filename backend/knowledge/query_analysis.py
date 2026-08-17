import re
from dataclasses import dataclass


DOMAIN_TERMS = {
    "agriculture": {"agriculture", "farmer", "farming", "crop", "kisan", "irrigation", "livestock", "fishery"},
    "business": {"business", "entrepreneur", "entrepreneurship", "enterprise", "startup", "self employment", "self-employment", "msme", "vendor"},
    "education": {"education", "student", "school", "college", "university", "scholarship", "fellowship", "tuition"},
    "employment": {"employment", "job", "skill", "training", "apprenticeship", "livelihood", "unemployed"},
    "finance": {"loan", "credit", "subsidy", "grant", "financial assistance", "bank", "insurance"},
    "health": {"health", "medical", "hospital", "treatment", "medicine", "disability", "maternity"},
    "housing": {"housing", "house", "home", "shelter", "awas", "construction"},
    "pension": {"pension", "retirement", "old age", "senior citizen"},
    "law_justice": {"legal aid", "justice", "public safety", "victim assistance", "rehabilitation"},
    "science_technology": {"science", "technology", "research", "innovation", "digital", "information technology"},
    "sports_culture": {"sport", "sports", "athlete", "culture", "artist", "art", "heritage"},
    "transport_infrastructure": {"transport", "vehicle", "road", "infrastructure", "mobility"},
    "tourism": {"tourism", "travel", "pilgrimage", "homestay"},
    "utility_sanitation": {"sanitation", "toilet", "water", "electricity", "utility", "waste"},
    "social_welfare": {"welfare", "social security", "food", "ration", "sanitation", "marriage assistance"},
    "women_child": {"woman", "women", "female", "girl", "mother", "child", "pregnancy", "widow"},
}

AUDIENCE_TERMS = {
    "women": {"woman", "women", "female", "girl", "mother", "widow"},
    "students": {"student", "students", "school", "college", "university", "scholar"},
    "farmers": {"farmer", "farmers", "farming", "kisan", "cultivator"},
    "entrepreneurs": {"entrepreneur", "entrepreneurs", "entrepreneurship", "business owner", "enterprise", "startup", "vendor"},
    "senior_citizens": {"senior citizen", "elderly", "old age", "retired"},
    "persons_with_disabilities": {"disabled", "disability", "divyang", "differently abled"},
    "workers": {"worker", "labour", "labor", "employee", "construction worker"},
    "children_youth": {"child", "children", "youth", "adolescent", "boy", "girl"},
    "veterans": {"veteran", "ex serviceman", "ex-serviceman", "armed forces", "soldier"},
    "artists_athletes": {"artist", "artisan", "athlete", "sportsperson", "player"},
    "transgender_people": {"transgender", "third gender"},
    "sc_st_obc_minority": {"scheduled caste", "scheduled tribe", "sc", "st", "obc", "minority", "tribal"},
}

INTENT_TERMS = {
    "eligibility": {"eligible", "eligibility", "qualify", "criteria", "who can apply", "am i eligible"},
    "benefits": {"benefit", "benefits", "amount", "coverage", "what does", "what support"},
    "documents": {"document", "documents", "certificate", "proof", "papers required"},
    "application": {"apply", "application", "register", "portal", "process", "how to get"},
    "comparison": {"compare", "difference", "better", "best", "versus", " vs "},
    "discovery": {"show schemes", "which schemes", "schemes for", "find scheme", "government scheme", "support for"},
}

EXPANSIONS = {
    "job": {"employment", "skill", "livelihood"}, "employment": {"job", "livelihood"},
    "business": {"enterprise", "entrepreneur", "self-employment", "msme"},
    "entrepreneur": {"business", "enterprise", "self-employment", "startup"},
    "loan": {"credit", "finance", "financial assistance"}, "subsidy": {"grant", "assistance"},
    "student": {"education", "scholarship", "fellowship"}, "college": {"education", "student", "scholarship"},
    "farmer": {"agriculture", "kisan", "crop"}, "farming": {"agriculture", "farmer", "crop"},
    "house": {"housing", "shelter", "awas"}, "home": {"housing", "shelter", "awas"},
    "medical": {"health", "hospital", "treatment"}, "health": {"medical", "insurance", "treatment"},
    "woman": {"women", "female"}, "women": {"woman", "female"},
    "pension": {"retirement", "old age", "social security"},
}

INDIAN_REGIONS = {
    "andhra pradesh", "arunachal pradesh", "assam", "bihar", "chhattisgarh", "goa", "gujarat", "haryana",
    "himachal pradesh", "jharkhand", "karnataka", "kerala", "madhya pradesh", "maharashtra", "manipur",
    "meghalaya", "mizoram", "nagaland", "odisha", "punjab", "rajasthan", "sikkim", "tamil nadu",
    "telangana", "tripura", "uttar pradesh", "uttarakhand", "west bengal", "delhi", "jammu and kashmir",
    "ladakh", "puducherry", "chandigarh", "lakshadweep", "andaman and nicobar islands", "dadra and nagar haveli",
}


@dataclass(frozen=True)
class QueryAnalysis:
    normalized: str
    original_terms: tuple[str, ...]
    expanded_terms: tuple[str, ...]
    intents: frozenset[str]
    domains: frozenset[str]
    audiences: frozenset[str]
    regions: frozenset[str]

    @property
    def discovery(self):
        return "discovery" in self.intents or "comparison" in self.intents


@dataclass(frozen=True)
class QueryPlan:
    original_query: str
    normalized_query: str
    scheme: str | None
    intent: str
    sub_intents: tuple[str, ...]
    search_queries: tuple[str, ...]
    required_sections: tuple[str, ...]
    needs_user_clarification: bool
    scheme_status: str = "not_identified"
    clarification_question: str | None = None

    def as_dict(self):
        intents = list(dict.fromkeys((self.intent, *self.sub_intents)))
        if self.intent == "application_information" and self.sub_intents:
            intents = list(self.sub_intents)
        return {
            "normalized_query": self.normalized_query,
            "scheme": self.scheme,
            "scheme_status": self.scheme_status,
            "intents": intents,
            "search_queries": list(self.search_queries),
            "required_sections": list(self.required_sections),
            "needs_clarification": self.needs_user_clarification,
            "clarification_question": self.clarification_question,
        }


QUERY_CORRECTIONS = {
    "dcoument": "document", "documnt": "document", "documnet": "document",
    "eligble": "eligible", "elgible": "eligible", "aply": "apply",
    "benifit": "benefit", "benifits": "benefits", "recieved": "received",
    "yojna": "yojana", "yojna": "yojana",
}


def _clean_query(value):
    text = re.sub(r"\s+", " ", str(value or "")).strip()
    for wrong, correct in QUERY_CORRECTIONS.items():
        text = re.sub(rf"\b{re.escape(wrong)}\b", correct, text, flags=re.I)
    return text


def _scheme_aliases(scheme):
    name = str(getattr(scheme, "name", "") or "").strip()
    slug = str(getattr(scheme, "slug", "") or "").replace("-", " ").strip()
    words = re.findall(r"[A-Za-z0-9]+", name)
    acronym = "".join(word[0] for word in words if word).casefold()
    parenthetical = re.findall(r"\(([^)]+)\)", name)
    aliases = [name, slug, acronym, *parenthetical]
    return [re.sub(r"[^\w]+", " ", alias.casefold()).strip() for alias in aliases if len(alias.replace("-", "")) >= 3]


def _resolve_scheme(query, known_schemes, prior_scheme=None):
    normalized = re.sub(r"[^\w]+", " ", query.casefold()).strip()
    padded = f" {normalized} "
    matches = []
    for scheme in known_schemes or ():
        aliases = _scheme_aliases(scheme)
        score = max((len(alias) for alias in aliases if f" {alias} " in padded), default=0)
        if score:
            matches.append((score, scheme))
    if matches:
        matches.sort(key=lambda item: item[0], reverse=True)
        return str(matches[0][1].name), "identified"
    discovery_wording = bool(re.search(r"\b(?:which|show|find|list|government)\b.*\b(?:schemes|yojanas)\b", normalized))
    if discovery_wording:
        return None, "not_identified"
    ignored = {"pm", "pradhan", "mantri", "prime", "minister", "government", "scheme", "yojana", "yojana", "apply", "student"}
    query_words = [word for word in normalized.split() if word not in ignored and len(word) >= 4]
    partial_matches = []
    for scheme in known_schemes or ():
        name = re.sub(r"[^\w]+", " ", str(scheme.name).casefold()).strip()
        phrase_match = any(
            f" {first} {second} " in f" {name} "
            for first, second in zip(query_words, query_words[1:])
        )
        distinctive_overlap = {word for word in query_words if f" {word} " in f" {name} "}
        if phrase_match or distinctive_overlap:
            partial_matches.append((len(distinctive_overlap), scheme))
    if partial_matches:
        best = max(score for score, _ in partial_matches)
        best_matches = [scheme for score, scheme in partial_matches if score == best]
        if len(best_matches) == 1 and best >= 2:
            return str(best_matches[0].name), "identified"
        return None, "ambiguous"
    referential = any(phrase in padded for phrase in (" this scheme ", " the scheme ", " my payment ", " my installment ", " it "))
    if prior_scheme and referential:
        return str(getattr(prior_scheme, "name", prior_scheme)), "identified"
    scheme_like = not discovery_wording and bool(re.search(r"\b(?:pm\s+\w+|[\w-]+\s+(?:scheme|yojana|scholarship))\b", normalized))
    return None, ("ambiguous" if scheme_like else "not_identified")


def plan_query(query, known_schemes=(), prior_scheme=None):
    """Convert citizen wording into a narrow, serializable retrieval plan."""
    original = str(query or "").strip()
    cleaned = _clean_query(original)
    lowered = cleaned.casefold()
    scheme, scheme_status = _resolve_scheme(cleaned, known_schemes, prior_scheme)
    subject = scheme or "scheme"

    checks = {
        "documents_required": any(term in lowered for term in ("document", "certificate", "papers", "proof")),
        "eligibility": any(term in lowered for term in ("eligible", "eligibility", "qualify", "can i get", "who can apply")) or bool(re.search(r"\bcan\s+.+?\s+apply\b", lowered)),
        "exclusions": any(term in lowered for term in ("who cannot apply", "not eligible", "ineligible", "excluded", "exclusion")),
        "application_timing": any(term in lowered for term in ("when can", "when user can", "when to apply", "application timing", "registration period")),
        "application_deadline": any(term in lowered for term in ("deadline", "last date", "application deadline", "closing date")),
        "where_to_apply": any(term in lowered for term in ("where", "which portal", "official website", "registration website")),
        "how_to_apply": any(term in lowered for term in ("how to apply", "application process", "register", "registration")),
        "payment_status": any(term in lowered for term in ("payment status", "payment not", "payment has not", "payment not came", "installment not", "money not")),
        "installment_date": any(term in lowered for term in ("installment date", "next installment", "payment date", "when payment")),
        "application_status": any(term in lowered for term in ("application status", "registration status", "check status")),
        "rejection_reason": any(term in lowered for term in ("rejected", "rejection", "not approved", "failed")),
        "grievance": any(term in lowered for term in ("grievance", "complaint", "helpline", "not received")),
        "contact_details": any(term in lowered for term in ("contact", "helpline", "phone number", "email")),
        "benefit_amount": any(term in lowered for term in ("how much", "money will", "benefit amount", "paisa kitna", "amount")),
        "benefits": any(term in lowered for term in ("benefit", "what does", "what support", "coverage")),
        "comparison": any(term in lowered for term in ("compare", "difference", "versus", " vs ", "which is better", "which is best")),
        "recommendation": any(term in lowered for term in ("recommend", "best scheme for me", "suitable for me")),
    }
    selected = [name for name, matched in checks.items() if matched]
    general = any(term in lowered for term in ("tell me about", "explain", "overview", "what is")) and not selected
    discovery = bool(re.search(r"\b(?:which|show|find|list)\b.*\b(?:schemes|yojanas)\b", lowered))

    if checks["documents_required"]:
        intent = "documents_required"
    elif checks["exclusions"]:
        intent = "exclusions"
    elif checks["eligibility"]:
        intent = "eligibility"
    elif checks["benefit_amount"]:
        intent = "benefit_amount"
    elif checks["payment_status"] or checks["installment_date"]:
        intent = "payment_issue" if checks["payment_status"] else "installment_information"
    elif checks["application_status"]:
        intent = "application_status"
    elif checks["rejection_reason"]:
        intent = "rejection_reason"
    elif checks["grievance"] or checks["contact_details"]:
        intent = "grievance"
    elif checks["comparison"]:
        intent = "scheme_comparison"
    elif checks["recommendation"]:
        intent = "scheme_recommendation"
    elif checks["application_timing"] or checks["application_deadline"] or checks["where_to_apply"] or checks["how_to_apply"]:
        intent = "application_information"
    elif checks["benefits"]:
        intent = "benefits"
    elif general:
        intent = "scheme_overview"
    elif discovery:
        intent = "scheme_discovery"
    else:
        intent = "scheme_search"

    sections, searches = [], []
    def add(section, search):
        if section not in sections:
            sections.append(section)
        if search and search not in searches:
            searches.append(search)

    if intent == "scheme_overview":
        for section in ("description", "benefits", "eligibility", "documents_required", "how_to_apply"):
            add(section, "")
        searches.append(f"{subject} overview benefits eligibility required documents how to apply")
    if checks["documents_required"]: add("documents_required", f"{subject} required documents registration")
    if checks["eligibility"]:
        add("eligibility", f"{subject} eligibility criteria")
        add("exclusions", f"{subject} exclusions ineligible beneficiaries")
    if checks["exclusions"]: add("exclusions", f"{subject} exclusions ineligible beneficiaries who cannot apply")
    if checks["benefit_amount"]: add("benefits", f"{subject} benefit amount financial assistance installment")
    if checks["benefits"]: add("benefits", f"{subject} benefits amount coverage")
    if checks["application_timing"]: add("application_timing", f"{subject} application timing registration period when to apply")
    if checks["application_deadline"]: add("application_deadline", f"{subject} application registration period deadline when to apply")
    if checks["where_to_apply"]:
        add("where_to_apply", f"{subject} where to apply online CSC official registration")
        add("official_website", f"{subject} official application website portal")
    if checks["how_to_apply"]: add("how_to_apply", f"{subject} official application process registration steps")
    if checks["payment_status"]:
        add("payment_status", f"{subject} payment status check official")
        add("payment_troubleshooting", f"{subject} payment not received failure reasons")
        add("grievance", f"{subject} payment grievance helpline")
    if checks["installment_date"]: add("installment_date", f"{subject} next installment payment date official")
    if checks["application_status"]: add("application_status", f"{subject} application registration status check")
    if checks["rejection_reason"]: add("rejection_reason", f"{subject} application rejection reasons correction")
    if checks["grievance"]: add("grievance", f"{subject} grievance complaint official")
    if checks["contact_details"]: add("contact_details", f"{subject} official helpline contact details")
    if checks["comparison"]: add("scheme_comparison", cleaned)
    if checks["recommendation"]: add("scheme_recommendation", cleaned)
    if discovery: add("scheme_discovery", cleaned)
    if not searches:
        searches.append(cleaned)

    needs_scheme = intent in {"documents_required", "eligibility", "exclusions", "benefit_amount", "application_information", "payment_issue", "installment_information", "application_status", "rejection_reason", "grievance"}
    clarification = scheme_status == "ambiguous" or (needs_scheme and scheme is None)
    normalized_query = cleaned
    if scheme:
        if intent == "documents_required": normalized_query = f"What documents are required for {scheme}?"
        elif intent == "eligibility": normalized_query = f"Am I eligible for {scheme}?"
        elif intent == "scheme_overview": normalized_query = f"Tell me about {scheme}."
        elif intent == "application_information" and (checks["application_timing"] or checks["application_deadline"]) and checks["where_to_apply"]:
            normalized_query = f"When can a user apply for {scheme} and where can they apply?"
    sub_intents = selected[1:] if selected and selected[0] == intent else selected
    clarification_question = None
    if clarification:
        clarification_question = ("Which exact government scheme do you mean? Please provide its full name or choose from matching schemes."
                                  if scheme_status == "ambiguous" else "Which government scheme is this question about?")
    return QueryPlan(original, normalized_query, scheme, intent, tuple(sub_intents), tuple(searches), tuple(sections),
                     clarification, scheme_status, clarification_question)


def _contains_phrase(text, phrase):
    return f" {phrase} " in f" {text} "


def analyze_query(query, tokenizer, multilingual_hints=None):
    normalized = re.sub(r"[^\w\u0600-\u06ff\u0900-\u0d7f\u1c50-\u1c7f]+", " ", str(query or "").casefold())
    normalized = re.sub(r"\s+", " ", normalized).strip()
    original = list(tokenizer(normalized))
    expansions = []
    for term in original:
        expansions.extend(EXPANSIONS.get(term, ()))
    for native_term, hints in (multilingual_hints or {}).items():
        if native_term.casefold() in normalized:
            expansions.extend(hints)
    searchable = " ".join([normalized, *expansions]).casefold()
    intents = frozenset(name for name, phrases in INTENT_TERMS.items() if any(phrase in searchable for phrase in phrases))
    domains = {name for name, phrases in DOMAIN_TERMS.items() if any(_contains_phrase(searchable, phrase) for phrase in phrases)}
    audiences = {name for name, phrases in AUDIENCE_TERMS.items() if any(_contains_phrase(searchable, phrase) for phrase in phrases)}
    # A request to discover entrepreneurship schemes usually includes credit,
    # grants, or subsidy support even when the citizen does not say "loan".
    if "discovery" in intents and "business" in domains and "entrepreneurs" in audiences:
        domains.add("finance")
    regions = frozenset(region for region in INDIAN_REGIONS if _contains_phrase(normalized, region))
    expanded = tuple(dict.fromkeys(tokenizer(" ".join(expansions))))
    return QueryAnalysis(normalized, tuple(original), expanded, intents, frozenset(domains), frozenset(audiences), regions)
