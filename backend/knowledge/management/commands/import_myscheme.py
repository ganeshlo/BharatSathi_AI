import html
import json
import os
import re
from datetime import date
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from django.utils.text import slugify

from knowledge.models import Document
from knowledge.services import process_document
from schemes.models import GovernmentSource, Scheme, SchemeCategory


API_ROOT = "https://api.myscheme.gov.in/schemes/v6/public/schemes"
CATALOG_URL = "https://rules.myscheme.gov.in/"
SCHEMES = [
    "pm-kisan", "apy", "pmay-u", "pmay-g", "pmuy", "pmuy2", "pmfby", "pmjdy",
    "pmjjby", "pmsby", "pmmy", "pm-svanidhi", "kcc", "tce-sc", "nmmss",
    "ab-pmjay", "pmmvy", "pmkvy-stt", "pmv", "csss-cus", "pmvs", "onorc",
    "pmbjp", "sui", "pmegp", "us",
]
SOURCE_LANGUAGES = ["as", "bn", "gu", "hi", "kn", "ks", "mai", "ml", "mr", "or", "pa", "ta", "te", "ur"]
LANGUAGE_NAMES = {"as":"Assamese","bn":"Bengali","gu":"Gujarati","hi":"Hindi","kn":"Kannada","ks":"Kashmiri","mai":"Maithili","ml":"Malayalam","mr":"Marathi","or":"Odia","pa":"Punjabi","ta":"Tamil","te":"Telugu","ur":"Urdu"}


def api_get(api_key, url):
    request = Request(url, headers={"x-api-key": api_key, "User-Agent": "BharatSathi/1.0"})
    with urlopen(request, timeout=30) as response:
        result = json.load(response)
    if result.get("status") != "Success" or not result.get("data"):
        raise ValueError(result.get("errorDescription") or "No data returned")
    return result["data"]


def plain(value):
    """Convert myScheme markdown/rich-text values to searchable plain text."""
    if value is None:
        return ""
    if isinstance(value, str):
        value = html.unescape(value)
        value = re.sub(r"<br\s*/?>", "\n", value, flags=re.I)
        value = re.sub(r"<[^>]+>", " ", value)
        value = re.sub(r"^\s*[-*#]+\s*", "", value, flags=re.M)
        return re.sub(r"[ \t]+", " ", value).strip()
    if isinstance(value, list):
        return "\n".join(filter(None, (plain(item) for item in value)))
    if isinstance(value, dict):
        preferred = ["text", "question", "answer_md", "label", "title", "url"]
        parts = [plain(value[key]) for key in preferred if key in value]
        if not parts:
            parts = [plain(item) for key, item in value.items() if key not in {"type", "value", "_id"}]
        return "\n".join(filter(None, parts))
    return str(value)


def parse_catalog(page):
    """Read the official eligibility engine's server-rendered scheme catalog."""
    match = re.search(r'<script[^>]+id=["\']__NEXT_DATA__["\'][^>]*>(.*?)</script>', page, flags=re.I | re.S)
    if not match:
        raise ValueError("Official myScheme catalog data was not found")
    payload = json.loads(html.unescape(match.group(1)))
    schemes = payload.get("props", {}).get("pageProps", {}).get("schemes", [])
    slugs = [str(item.get("slug", "")).strip() for item in schemes if re.fullmatch(r"[a-z0-9-]+", str(item.get("slug", "")).strip())]
    if not slugs:
        raise ValueError("Official myScheme catalog contained no valid scheme slugs")
    return list(dict.fromkeys(slugs))


def official_catalog_slugs():
    request = Request(CATALOG_URL, headers={"User-Agent": "BharatSathi/1.0"})
    with urlopen(request, timeout=30) as response:
        return parse_catalog(response.read().decode("utf-8", errors="ignore"))


class Command(BaseCommand):
    help = "Import the curated starter set or discover the complete current official myScheme catalog."

    def add_arguments(self, parser):
        parser.add_argument("--verify", action="store_true", help="Explicitly verify imported snapshots after review of the official source.")
        parser.add_argument("--slugs", nargs="*", help="Optional myScheme slugs; defaults to the curated starter set.")
        parser.add_argument("--all", action="store_true", help="Import the complete current catalog published by the official myScheme eligibility engine.")
        parser.add_argument("--limit", type=int, help="Limit this run for safe, resumable catalog batches (primarily used with --all).")
        parser.add_argument("--languages", nargs="*", choices=SOURCE_LANGUAGES,
                            help="Languages in addition to English. Curated imports default to all published translations; --all defaults to English.")

    def handle(self, *args, **options):
        api_key = os.getenv("MYSCHEME_API_KEY")
        if not api_key:
            raise CommandError("Set MYSCHEME_API_KEY to the public key used by the official myScheme web application.")
        if options["all"] and options["slugs"] is not None:
            raise CommandError("Use either --all or --slugs, not both.")
        if options["limit"] is not None and options["limit"] < 1:
            raise CommandError("--limit must be a positive number.")
        catalog_slugs = official_catalog_slugs() if options["all"] else []
        slugs = catalog_slugs if options["all"] else (options["slugs"] or SCHEMES)
        if options["limit"]:
            slugs = slugs[:options["limit"]]
        languages = options["languages"] if options["languages"] is not None else ([] if options["all"] else SOURCE_LANGUAGES)
        if options["all"]:
            self.stdout.write(f"Official catalog contains {len(catalog_slugs)} schemes; processing {len(slugs)} English records in this run unless --languages was supplied.")
        imported, failed = 0, []
        for slug in slugs:
            try:
                self.import_scheme(api_key, slug, options["verify"], languages)
                imported += 1
                self.stdout.write(self.style.SUCCESS(f"Imported {slug}"))
            except Exception as exc:
                failed.append((slug, str(exc)))
                self.stderr.write(self.style.WARNING(f"Skipped {slug}: {exc}"))
        self.stdout.write(f"Completed: {imported} imported, {len(failed)} skipped.")
        if failed:
            self.stdout.write("Skipped slugs: " + ", ".join(slug for slug, _ in failed))

    def import_scheme(self, api_key, slug, verify, languages):
        data = api_get(api_key, f"{API_ROOT}?{urlencode({'slug': slug, 'lang': 'en'})}")
        scheme_id, localized = data["_id"], data["en"]
        basic, content = localized["basicDetails"], localized["schemeContent"]
        eligibility = localized.get("eligibilityCriteria", {})
        documents = api_get(api_key, f"{API_ROOT}/{scheme_id}/documents?lang=en").get("en", {})
        try:
            faqs = api_get(api_key, f"{API_ROOT}/{scheme_id}/faqs?lang=en").get("en", {}).get("faqs", [])
        except Exception:
            faqs = []
        try:
            channels = api_get(api_key, f"{API_ROOT}/{scheme_id}/applicationchannel").get("applicationChannel", [])
        except Exception:
            channels = []

        name = basic["schemeName"]
        ministry = plain(basic.get("nodalMinistryName")) or "Government of India"
        department = plain(basic.get("nodalDepartmentName")) or ministry
        category_name = plain((basic.get("schemeCategory") or [{"label": "Citizen Services"}])[0])
        category_slug = slugify(category_name)[:50] or "citizen-services"
        category, _ = SchemeCategory.objects.get_or_create(slug=category_slug, defaults={"name": category_name[:100]})
        page_url = f"https://www.myscheme.gov.in/schemes/{slug}"
        source, _ = GovernmentSource.objects.get_or_create(
            name=f"myScheme — {ministry}"[:200], department=department[:200],
            defaults={"official_url": page_url, "is_official": True},
        )
        required_text = plain(documents.get("documentsRequired_md") or documents.get("documents_required"))
        required_documents = [line.strip(" 0123456789.-") for line in required_text.splitlines() if line.strip()]
        application = plain(localized.get("applicationProcess"))
        channel_text = plain(channels)
        if channel_text:
            application = f"{application}\n\nApplication channels:\n{channel_text}".strip()
        scheme, _ = Scheme.objects.update_or_create(
            slug=slug,
            defaults={
                "name": name[:250], "summary": plain(content.get("briefDescription")) or plain(content.get("detailedDescription_md"))[:1000],
                "benefits": plain(content.get("benefits_md") or content.get("benefits")),
                "application_process": application, "required_documents": required_documents,
                "state": "", "category": category, "source": source, "status": "ACTIVE",
                "last_verified_at": timezone.now() if verify else None,
            },
        )

        sections = [
            ("Scheme", name), ("Government level and ministry", plain({"level": basic.get("level"), "ministry": basic.get("nodalMinistryName"), "department": basic.get("nodalDepartmentName")})),
            ("Summary", plain(content.get("briefDescription"))),
            ("Detailed description", plain(content.get("detailedDescription_md") or content.get("detailedDescription"))),
            ("Benefits", plain(content.get("benefits_md") or content.get("benefits"))),
            ("Eligibility", plain(eligibility.get("eligibilityDescription_md") or eligibility.get("eligibilityDescription"))),
            ("Exclusions", plain(content.get("exclusions_md") or content.get("exclusions"))),
            ("Required documents", required_text), ("Application process", application),
            ("Official references", plain(content.get("references"))), ("Frequently asked questions", plain(faqs)),
            ("Source and provenance", f"Official myScheme page: {page_url}\nmyScheme record ID: {scheme_id}\nImported and reviewed on: {date.today().isoformat()}"),
        ]
        snapshot = "\n\n".join(f"{title}\n{text}" for title, text in sections if text)
        version = int(date.today().strftime("%Y%m%d"))
        document, created = Document.objects.get_or_create(
            source=source, title=f"{name} — official myScheme snapshot", version=version,
            defaults={"scheme": scheme, "source_url": page_url, "language": "en", "status": "UPLOADED"},
        )
        document.scheme, document.source_url, document.language = scheme, page_url, "en"
        if document.chunks.exists():
            document.status = "VERIFIED" if verify else document.status
            document.last_verified_date = date.today() if verify else document.last_verified_date
            document.processing_error = ""
            document.save(update_fields=["scheme", "source_url", "language", "status", "last_verified_date", "processing_error", "updated_at"])
        else:
            if document.file:
                document.file.delete(save=False)
            document.file.save(f"{slug}-{version}.txt", ContentFile(snapshot.encode("utf-8")), save=False)
            document.status, document.processing_error = "UPLOADED", ""
            document.save()
            process_document(document)
            if document.status != "PROCESSED":
                raise ValueError(document.processing_error or "Document processing failed")
            if verify:
                document.status, document.last_verified_date = "VERIFIED", date.today()
                document.save(update_fields=["status", "last_verified_date", "updated_at"])
        for language in languages:
            try:
                self.import_translation(api_key, slug, scheme_id, scheme, source, version, verify, language)
            except Exception as exc:
                self.stderr.write(self.style.WARNING(f"{LANGUAGE_NAMES[language]} snapshot unavailable for {slug}: {exc}"))

    def import_translation(self, api_key, slug, scheme_id, scheme, source, version, verify, language):
        data = api_get(api_key, f"{API_ROOT}?{urlencode({'slug': slug, 'lang': language})}")
        localized = data.get(language)
        if not localized:
            raise ValueError(f"no {LANGUAGE_NAMES[language]} record returned")
        basic, content = localized["basicDetails"], localized["schemeContent"]
        eligibility = localized.get("eligibilityCriteria", {})
        documents = api_get(api_key, f"{API_ROOT}/{scheme_id}/documents?lang={language}").get(language, {})
        try:
            faqs = api_get(api_key, f"{API_ROOT}/{scheme_id}/faqs?lang={language}").get(language, {}).get("faqs", [])
        except Exception:
            faqs = []
        required_text = plain(documents.get("documentsRequired_md") or documents.get("documents_required"))
        application = plain(localized.get("applicationProcess"))
        name = basic.get("schemeName") or scheme.name
        page_url = f"https://www.myscheme.gov.in/{language}/schemes/{slug}"
        sections = [
            ("Scheme", name), ("Summary", plain(content.get("briefDescription"))),
            ("Detailed description", plain(content.get("detailedDescription_md") or content.get("detailedDescription"))),
            ("Benefits", plain(content.get("benefits_md") or content.get("benefits"))),
            ("Eligibility", plain(eligibility.get("eligibilityDescription_md") or eligibility.get("eligibilityDescription"))),
            ("Exclusions", plain(content.get("exclusions_md") or content.get("exclusions"))),
            ("Required documents", required_text), ("Application process", application),
            ("Official references", plain(content.get("references"))), ("Frequently asked questions", plain(faqs)),
            ("Source", f"Official myScheme page: {page_url}\nmyScheme record ID: {scheme_id}\nVerified on: {date.today().isoformat()}"),
        ]
        snapshot = "\n\n".join(f"{title}\n{text}" for title, text in sections if text)
        document, _ = Document.objects.get_or_create(
            source=source, title=f"{name} — official myScheme {LANGUAGE_NAMES[language]} snapshot", version=version,
            defaults={"scheme": scheme, "source_url": page_url, "language": language, "status": "UPLOADED"},
        )
        document.scheme, document.source_url, document.language = scheme, page_url, language
        if document.chunks.exists():
            document.status = "VERIFIED" if verify else document.status
            document.last_verified_date = date.today() if verify else document.last_verified_date
            document.processing_error = ""
            document.save(update_fields=["scheme", "source_url", "language", "status", "last_verified_date", "processing_error", "updated_at"])
            return
        if document.file:
            document.file.delete(save=False)
        document.file.save(f"{slug}-{language}-{version}.txt", ContentFile(snapshot.encode("utf-8")), save=False)
        document.status, document.processing_error = "UPLOADED", ""
        document.save()
        process_document(document)
        if document.status != "PROCESSED":
            raise ValueError(document.processing_error or f"{LANGUAGE_NAMES[language]} document processing failed")
        if verify:
            document.status, document.last_verified_date = "VERIFIED", date.today()
            document.save(update_fields=["status", "last_verified_date", "updated_at"])
