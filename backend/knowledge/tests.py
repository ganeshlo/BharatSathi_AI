import tempfile
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from rest_framework.test import APITestCase
from schemes.models import GovernmentSource
from .models import Document
from types import SimpleNamespace
from .services import MULTILINGUAL_HINTS, embed_text, resolve_explicit_scheme_ids, retrieve, split_text, tokens
from .query_analysis import analyze_query, plan_query
from .management.commands.import_myscheme import parse_catalog, plain
from chat.services import build_answer
class KnowledgeServiceTests(TestCase):
    def test_embedding_is_stable_and_normalized(self):
        self.assertEqual(embed_text("education support"), embed_text("education support"))
        self.assertEqual(len(embed_text("hello")), 384)
    def test_chunk_overlap(self):
        chunks = split_text("word " * 500, size=300, overlap=40)
        self.assertGreater(len(chunks), 2)
        self.assertTrue(all(chunks))
    def test_official_rich_text_is_cleaned(self):
        self.assertEqual(plain({"type":"paragraph", "children":[{"text":"Benefit &amp; support"}]}), "Benefit & support")
    def test_query_analysis_understands_intent_audience_domain_and_region(self):
        analysis = analyze_query("Which business loans can women entrepreneurs apply for in Karnataka?", tokens, MULTILINGUAL_HINTS)
        self.assertIn("application", analysis.intents)
        self.assertIn("business", analysis.domains)
        self.assertIn("women", analysis.audiences)
        self.assertIn("entrepreneurs", analysis.audiences)
        self.assertIn("karnataka", analysis.regions)
        self.assertIn("credit", analysis.expanded_terms)
    def test_multilingual_query_expands_to_search_concepts(self):
        analysis = analyze_query("ಮಹಿಳಾ ಉದ್ಯಮ ಸಾಲ", tokens, MULTILINGUAL_HINTS)
        self.assertIn("women", analysis.expanded_terms)
    def test_query_planner_builds_precise_multi_part_application_searches(self):
        pm_kisan = SimpleNamespace(name="Pradhan Mantri Kisan Samman Nidhi (PM-KISAN)", slug="pm-kisan")
        plan = plan_query("when user can apply scheme and where for pm kisan", [pm_kisan]).as_dict()
        self.assertEqual(plan["scheme"], "Pradhan Mantri Kisan Samman Nidhi (PM-KISAN)")
        self.assertEqual(plan["scheme_status"], "identified")
        self.assertEqual(plan["intents"], ["application_timing", "where_to_apply"])
        self.assertIn("application_timing", plan["required_sections"])
        self.assertIn("where_to_apply", plan["required_sections"])
        self.assertIn("official_website", plan["required_sections"])
        self.assertFalse(plan["needs_clarification"])
    def test_query_planner_limits_document_search_to_documents(self):
        pm_kisan = SimpleNamespace(name="Pradhan Mantri Kisan Samman Nidhi (PM-KISAN)", slug="pm-kisan")
        plan = plan_query("pm kisan dcoument", [pm_kisan]).as_dict()
        self.assertEqual(plan["normalized_query"], "What documents are required for Pradhan Mantri Kisan Samman Nidhi (PM-KISAN)?")
        self.assertEqual(plan["intents"], ["documents_required"])
        self.assertEqual(plan["required_sections"], ["documents_required"])
        self.assertEqual(plan["search_queries"], ["Pradhan Mantri Kisan Samman Nidhi (PM-KISAN) required documents registration"])
    def test_query_planner_uses_prior_scheme_for_payment_followup(self):
        pm_kisan = SimpleNamespace(name="PM-KISAN", slug="pm-kisan")
        plan = plan_query("my payment not came", [pm_kisan], pm_kisan).as_dict()
        self.assertEqual(plan["scheme"], "PM-KISAN")
        self.assertEqual(plan["intents"][0], "payment_issue")
        self.assertFalse(plan["needs_clarification"])
    def test_query_planner_requests_scheme_for_context_free_payment_issue(self):
        plan = plan_query("my payment not came").as_dict()
        self.assertIsNone(plan["scheme"])
        self.assertTrue(plan["needs_clarification"])
    def test_query_planner_resolves_confident_partial_scheme_name(self):
        ayushman = SimpleNamespace(name="Ayushman Bharat - Pradhan Mantri Jan Arogya Yojana", slug="ab-pmjay")
        plan = plan_query("Who can apply for Ayushman Bharat?", [ayushman]).as_dict()
        self.assertEqual(plan["scheme_status"], "identified")
        self.assertEqual(plan["intents"], ["eligibility"])
        self.assertFalse(plan["needs_clarification"])
    def test_query_planner_marks_incomplete_scholarship_name_ambiguous(self):
        schemes = [
            SimpleNamespace(name="National Means-cum-Merit Scholarship Scheme", slug="nmmss"),
            SimpleNamespace(name="PM Scholarship Scheme for Central Armed Police Forces", slug="pmss"),
        ]
        plan = plan_query("Can a student apply for PM Scholarship?", schemes).as_dict()
        self.assertIsNone(plan["scheme"])
        self.assertEqual(plan["scheme_status"], "ambiguous")
        self.assertEqual(plan["intents"], ["eligibility"])
        self.assertTrue(plan["needs_clarification"])
        self.assertIsNotNone(plan["clarification_question"])
    def test_plural_category_question_remains_discovery_not_ambiguous_name(self):
        plan = plan_query("Which education schemes support college students?").as_dict()
        self.assertEqual(plan["scheme_status"], "not_identified")
        self.assertEqual(plan["intents"], ["scheme_discovery"])
        self.assertFalse(plan["needs_clarification"])
    def test_official_catalog_parser_extracts_unique_safe_slugs(self):
        page = '<script id="__NEXT_DATA__" type="application/json">{"props":{"pageProps":{"schemes":[{"slug":"pm-kisan"},{"slug":"pm-kisan"},{"slug":"pmay-u"}]}}}</script>'
        self.assertEqual(parse_catalog(page), ["pm-kisan", "pmay-u"])
    def test_named_scheme_resolution_handles_name_acronym_and_typo(self):
        apy = SimpleNamespace(id=1, name="Atal Pension Yojana", slug="apy")
        other = SimpleNamespace(id=2, name="Pradhan Mantri Ujjwala Yojana 2.0", slug="pmuy2")
        schemes = [apy, other]
        self.assertEqual(resolve_explicit_scheme_ids("Tell me about Atal Pension Yojana", schemes)[0], {1})
        self.assertEqual(resolve_explicit_scheme_ids("Explain APY", schemes)[0], {1})
        self.assertEqual(resolve_explicit_scheme_ids("Tell me about Atal Penson Yojna", schemes)[0], {1})
    def test_scheme_family_resolution_keeps_only_family_variants(self):
        urban = SimpleNamespace(id=1, name="Pradhan Mantri Awas Yojana Urban", slug="pmay-u")
        rural = SimpleNamespace(id=2, name="Pradhan Mantri Awas Yojana Gramin", slug="pmay-g")
        ujjwala = SimpleNamespace(id=3, name="Pradhan Mantri Ujjwala Yojana", slug="pmuy")
        self.assertEqual(resolve_explicit_scheme_ids("What documents are needed for PMAY?", [urban, rural, ujjwala])[0], {1, 2})
    def test_unknown_named_scheme_is_not_replaced_by_nearest_scheme(self):
        apy = SimpleNamespace(id=1, name="Atal Pension Yojana", slug="apy")
        matches, attempted = resolve_explicit_scheme_ids("Tell me about Imaginary Citizen Yojana", [apy])
        self.assertEqual(matches, set())
        self.assertTrue(attempted)
    def test_criminal_law_question_is_not_matched_to_a_scheme(self):
        answer, matches, web_sources = build_answer("Which law is for murder?")
        self.assertEqual(matches, [])
        self.assertEqual(web_sources, [])
        self.assertIn("not criminal-law questions", answer)

class DocumentWorkflowTests(APITestCase):
    def setUp(self):
        self.media_dir = tempfile.TemporaryDirectory()
        self.settings_override = override_settings(MEDIA_ROOT=self.media_dir.name)
        self.settings_override.enable()
        self.admin = User.objects.create_superuser("admin", "admin@example.com", "SafePass123!")
        self.client.force_authenticate(self.admin)
        self.source = GovernmentSource.objects.create(name="Official test source", department="Test department", official_url="https://example.gov.in")
    def test_process_then_explicitly_verify_document(self):
        upload = SimpleUploadedFile("notice.txt", b"Verified education assistance details for eligible students.", content_type="text/plain")
        created = self.client.post("/api/admin/documents/", {"title":"Test notice", "source":self.source.id, "file":upload, "source_url":"https://example.gov.in/notice"}, format="multipart")
        self.assertEqual(created.status_code, 201)
        document_id = created.data["id"]
        processed = self.client.post(f"/api/admin/documents/{document_id}/process/")
        self.assertEqual(processed.data["status"], "PROCESSED")
        self.assertEqual(Document.objects.get(id=document_id).chunks.count(), 1)
        verified = self.client.post(f"/api/admin/documents/{document_id}/verify/")
        self.assertEqual(verified.data["status"], "VERIFIED")
        self.assertEqual(retrieve("education assistance")[0][1].document_id, document_id)
        self.assertEqual(retrieve("murder"), [])
    def tearDown(self):
        self.settings_override.disable()
        self.media_dir.cleanup()
        super().tearDown()
