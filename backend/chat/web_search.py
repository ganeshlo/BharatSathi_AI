import json
import re
from html import unescape
from io import BytesIO
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from django.conf import settings
from pypdf import PdfReader

OFFICIAL_DOMAINS = ("gov.in", "nic.in")
CURATED_SOURCES = [
    {"title": "Women Entrepreneurship Platform — NITI Aayog", "url": "https://www.niti.gov.in/divisions/division/data-management-and-analysis",
     "triggers": ("women entrepreneur", "woman entrepreneur", "female entrepreneur", "women business"),
     "focus": "the women entrepreneurship platform"},
    {"title": "Prime Minister Employment Generation Programme — Ministry of MSME",
     "url": "https://www.msme.gov.in/offerings/schemes-and-services/details/prime-minister-employment-generation-programme-and-other-credit-support-schemes-1-MDMzETMtQWa",
     "triggers": ("women entrepreneur", "woman entrepreneur", "business loan", "self employment", "pmegp")},
    {"title": "TREAD Scheme for Women — Press Information Bureau",
     "url": "https://www.pib.gov.in/PressReleasePage.aspx?PRID=1498167&reg=48&lang=2",
     "triggers": ("women entrepreneur", "woman entrepreneur", "tread", "women business")},
]

def is_official_url(url):
    try:
        hostname = (urlparse(url).hostname or "").lower()
        return any(hostname == domain or hostname.endswith("." + domain) for domain in OFFICIAL_DOMAINS)
    except ValueError:
        return False

def fetch_official_source(source, query):
    if not is_official_url(source["url"]):
        return None
    request = Request(source["url"], headers={"User-Agent": "BharatSathi/1.0"})
    try:
        with urlopen(request, timeout=15) as response:
            content_type = response.headers.get("Content-Type", "")
            raw = response.read(2_000_000)
        if "pdf" in content_type or source["url"].lower().endswith(".pdf"):
            text = " ".join((page.extract_text() or "") for page in PdfReader(BytesIO(raw)).pages[:20])
        else:
            text = raw.decode("utf-8", errors="ignore")
            text = re.sub(r"<(script|style|nav|footer)[^>]*>.*?</\1>", " ", text, flags=re.I | re.S)
            text = unescape(re.sub(r"<[^>]+>", " ", text))
        text = " ".join(text.split())
        focus = source.get("focus", "").lower()
        focus_position = text.lower().find(focus) if focus else -1
        if focus_position >= 0:
            snippet = text[focus_position:focus_position + 1200]
            return {"title": source["title"], "url": source["url"], "content": snippet, "score": 1.0}
        query_terms = {term.lower() for term in re.findall(r"\w+", query) if len(term) > 3}
        sentences = re.split(r"(?<=[.!?])\s+", text)
        ranked = sorted(sentences, key=lambda sentence: sum(term in sentence.lower() for term in query_terms), reverse=True)
        snippet = " ".join(sentence for sentence in ranked[:6] if len(sentence) > 35)[:1200]
        if not snippet:
            return None
        return {"title": source["title"], "url": source["url"], "content": snippet, "score": 1.0}
    except Exception:
        return None

def search_official_web(query, limit=4):
    """Search current official government pages when a Tavily key is configured."""
    lowered = query.lower()
    results = []
    for source in CURATED_SOURCES:
        if any(trigger in lowered for trigger in source["triggers"]):
            result = fetch_official_source(source, query)
            if result:
                results.append(result)
    if not settings.TAVILY_API_KEY:
        return results[:limit]
    body = json.dumps({
        "api_key": settings.TAVILY_API_KEY,
        "query": f"{query} India government scheme official",
        "search_depth": "advanced", "max_results": limit * 2,
        "include_domains": list(OFFICIAL_DOMAINS), "include_answer": False,
    }).encode()
    request = Request("https://api.tavily.com/search", data=body,
                      headers={"Content-Type": "application/json", "User-Agent": "BharatSathi/1.0"})
    try:
        with urlopen(request, timeout=20) as response:
            payload = json.load(response)
    except Exception:
        return results[:limit]
    for item in payload.get("results", []):
        url = item.get("url", "")
        if not is_official_url(url):
            continue
        content = " ".join(str(item.get("content", "")).split())[:1200]
        if not content:
            continue
        if any(existing["url"] == url for existing in results):
            continue
        results.append({"title": item.get("title") or urlparse(url).hostname, "url": url,
                        "content": content, "score": float(item.get("score") or 0)})
        if len(results) == limit:
            break
    return results
