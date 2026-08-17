import re

def compare(actual, operator, expected):
    if operator == "eq": return str(actual).lower() == str(expected).lower()
    if operator == "neq": return str(actual).lower() != str(expected).lower()
    if operator == "gte": return float(actual) >= float(expected)
    if operator == "lte": return float(actual) <= float(expected)
    if operator == "in": return str(actual).lower() in [str(x).lower() for x in expected]
    if operator == "contains": return str(expected).lower() in str(actual).lower()
    return False

def assess_scheme(scheme, profile):
    reasons, missing, failures = [], [], []
    rules = list(scheme.eligibility_rules.all())
    if not rules:
        return {"scheme": scheme, "status": "MORE_INFORMATION_REQUIRED", "reasons": [], "failed_criteria": [],
                "missing_information": ["structured eligibility rules are awaiting administrative review"]}
    for rule in rules:
        actual = profile.get(rule.field)
        if actual in (None, ""):
            if rule.required: missing.append(rule.field)
            continue
        try:
            if compare(actual, rule.operator, rule.value): reasons.append(rule.description)
            else: failures.append(rule.description)
        except (TypeError, ValueError): missing.append(rule.field)
    status = "DOES_NOT_APPEAR_ELIGIBLE" if failures else ("MORE_INFORMATION_REQUIRED" if missing else "POTENTIALLY_ELIGIBLE")
    return {"scheme": scheme, "status": status, "reasons": reasons, "failed_criteria": failures, "missing_information": sorted(set(missing))}


def enrich_recommendation(result, profile):
    """Rank usefulness without changing the deterministic eligibility status."""
    scheme = result["scheme"]
    score = {"POTENTIALLY_ELIGIBLE": 65, "MORE_INFORMATION_REQUIRED": 35, "DOES_NOT_APPEAR_ELIGIBLE": 5}[result["status"]]
    why = list(result["reasons"])
    score += min(len(result["reasons"]) * 8, 20)
    score -= min(len(result["failed_criteria"]) * 15, 40)
    requested_state = str(profile.get("state") or "").casefold().strip()
    scheme_state = str(scheme.state or "").casefold().strip()
    if requested_state:
        if not scheme_state:
            score += 5
            why.append("Available nationally according to the structured scheme record")
        elif requested_state == scheme_state:
            score += 12
            why.append(f"Matches the selected state: {profile['state']}")
        else:
            score -= 25
    purpose_terms = {term for term in re.findall(r"\w+", str(profile.get("purpose") or "").casefold()) if len(term) > 2}
    searchable = f"{scheme.name} {scheme.summary} {scheme.benefits} {scheme.category.name}".casefold()
    purpose_matches = sorted(term for term in purpose_terms if term in searchable)
    if purpose_matches:
        score += min(len(purpose_matches) * 5, 20)
        why.append("Matches requested support: " + ", ".join(purpose_matches[:4]))
    missing_profile = [field for field in ["age", "state", "occupation", "annual_income", "category", "gender", "purpose"] if profile.get(field) in (None, "")]
    result["match_score"] = max(0, min(100, score))
    result["why_recommended"] = list(dict.fromkeys(why))
    result["missing_profile_fields"] = missing_profile
    result["application_checklist"] = list(scheme.required_documents or [])
    return result
