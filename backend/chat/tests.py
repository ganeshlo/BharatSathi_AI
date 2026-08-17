from django.contrib.auth.models import User
from django.test import SimpleTestCase, TestCase
from rest_framework.test import APITestCase
from unittest.mock import patch
from .models import Conversation, Message
from types import SimpleNamespace
from .services import build_answer, concise, conversational_response, contextualize_scheme_followup, extract_section, focused_document_answer, is_recently_added_scheme_question, is_scheme_count_question, llm_configuration_ready
from knowledge.models import Document, DocumentChunk
from schemes.models import GovernmentSource, Scheme, SchemeCategory
from django.test import override_settings
from .web_search import is_official_url

class OfficialWebSourceTests(SimpleTestCase):
    def test_government_subdomains_are_allowed(self):
        self.assertTrue(is_official_url("https://www.niti.gov.in/example"))
        self.assertTrue(is_official_url("https://example.nic.in/page"))
    def test_lookalike_and_commercial_domains_are_rejected(self):
        self.assertFalse(is_official_url("https://gov.in.example.com/page"))
        self.assertFalse(is_official_url("https://example.com/page"))

    @override_settings(LLM_API_URL="http://127.0.0.1:11434/v1/chat/completions", LLM_MODEL="llama3.1:8b", LLM_API_KEY="")
    def test_local_llm_does_not_require_api_key(self):
        self.assertTrue(llm_configuration_ready())

    @override_settings(LLM_API_URL="", LLM_MODEL="", LLM_API_KEY="")
    def test_fallback_is_used_without_endpoint_and_model(self):
        self.assertFalse(llm_configuration_ready())


class GroundedAnswerFormattingTests(SimpleTestCase):
    def test_extracts_named_document_section(self):
        text = "Summary A useful scheme. Benefits Loans and training. Eligibility Adults."
        self.assertEqual(extract_section(text, "Benefits", ["Eligibility"]), "Loans and training.")

    def test_concise_decodes_source_html_entities(self):
        self.assertEqual(concise("SHISHU &amp; KISHORE", 100), "SHISHU & KISHORE")

    def test_document_question_formatter_returns_only_deduplicated_bullets(self):
        scheme = SimpleNamespace(id=1, name="PM-KISAN", required_documents=["Aadhaar Card", "Landholding papers", "Aadhaar Card", "Savings Bank Account"])
        chunk = SimpleNamespace(document=SimpleNamespace(scheme=scheme))
        answer, selected = focused_document_answer([(9.0, chunk)])
        self.assertEqual(answer, "- Aadhaar Card\n- Landholding papers\n- Savings Bank Account")
        self.assertEqual(selected, [(9.0, chunk)])

    def test_basic_greeting_does_not_enter_scheme_retrieval(self):
        self.assertIn("Hello", conversational_response("Hi", "en"))

    def test_combined_greeting_and_wellbeing_is_conversational(self):
        self.assertIn("doing well", conversational_response("Hello, how are you?", "en"))

    def test_scheme_question_is_not_mistaken_for_small_talk(self):
        self.assertIsNone(conversational_response("Hi, show schemes for students", "en"))

    def test_greeting_uses_selected_supported_language(self):
        self.assertIn("ನಮಸ್ಕಾರ", conversational_response("ನಮಸ್ಕಾರ", "kn"))

    def test_referential_followup_is_grounded_in_previous_schemes(self):
        schemes = [SimpleNamespace(name="Stand-Up India"), SimpleNamespace(name="Udyogini Scheme")]
        query, selected, mode = contextualize_scheme_followup("In this, which scheme is good?", schemes)
        self.assertEqual(mode, "comparison")
        self.assertEqual(selected, schemes)
        self.assertIn("Stand-Up India", query)
        self.assertIn("Udyogini Scheme", query)

    def test_unrelated_new_question_does_not_reuse_previous_schemes(self):
        schemes = [SimpleNamespace(name="Stand-Up India")]
        query, selected, mode = contextualize_scheme_followup("Which schemes support farmers?", schemes)
        self.assertFalse(mode)
        self.assertEqual(query, "Which schemes support farmers?")
        self.assertEqual(selected, [])

    def test_short_eligibility_question_continues_previous_scheme(self):
        scheme = SimpleNamespace(id=7, name="Atal Pension Yojana", slug="apy")
        query, selected, mode = contextualize_scheme_followup("Below 17 age person can apply?", [scheme], [scheme])
        self.assertEqual(mode, "continuation")
        self.assertEqual(selected, [scheme])
        self.assertIn("Atal Pension Yojana", query)

    def test_explicit_different_scheme_starts_new_subject(self):
        previous = SimpleNamespace(id=7, name="Atal Pension Yojana", slug="apy")
        pmay = SimpleNamespace(id=8, name="Pradhan Mantri Awas Yojana", slug="pmay")
        query, selected, mode = contextualize_scheme_followup("Can I apply for PMAY?", [previous], [previous, pmay])
        self.assertFalse(mode)
        self.assertEqual(selected, [])

    @override_settings(TAVILY_API_KEY="")
    def test_personalized_recommendation_asks_for_missing_profile_details(self):
        answer, matches, web = build_answer("Which scheme is best for me?", "en", citizen_profile={})
        self.assertIn("need a little more information", answer)
        self.assertIn("state", answer)
        self.assertEqual(matches, [])
        self.assertEqual(web, [])


class SchemeCountIntentTests(TestCase):
    def setUp(self):
        source = GovernmentSource.objects.create(name="Official source", department="Government", official_url="https://example.gov.in")
        category = SchemeCategory.objects.create(name="Education", slug="education")
        verified = Scheme.objects.create(name="Verified scheme", slug="verified-scheme", summary="Summary", category=category, source=source, status="ACTIVE")
        Scheme.objects.create(name="Unverified scheme", slug="unverified-scheme", summary="Summary", category=category, source=source, status="ACTIVE")
        Scheme.objects.create(name="Draft scheme", slug="draft-scheme", summary="Summary", category=category, source=source, status="DRAFT")
        Document.objects.create(title="Verified document", scheme=verified, source=source, language="en", version="1", status="VERIFIED")

    def test_recognizes_broad_scheme_count_question(self):
        self.assertTrue(is_scheme_count_question("How many schemes are there?"))

    def test_does_not_capture_filtered_discovery_question(self):
        self.assertFalse(is_scheme_count_question("How many schemes are there for women entrepreneurs?"))

    @override_settings(TAVILY_API_KEY="")
    def test_count_answer_separates_local_and_national_scope(self):
        answer, matches, web = build_answer("How many schemes are there?", "en")
        self.assertIn("1 active schemes backed by verified source documents", answer)
        self.assertIn("over 4,700", answer)
        self.assertIn("[W1]", answer)
        self.assertEqual(matches, [])
        self.assertEqual(web[0]["url"], "https://www.myscheme.gov.in/faqs")


class RecentSchemeIntentTests(TestCase):
    def setUp(self):
        source = GovernmentSource.objects.create(name="Recent source", department="Government", official_url="https://recent.gov.in")
        category = SchemeCategory.objects.create(name="Business", slug="business")
        older = Scheme.objects.create(name="Older Scheme", slug="older-scheme", summary="Older", category=category, source=source, status="ACTIVE")
        latest = Scheme.objects.create(name="Latest Imported Scheme", slug="latest-imported-scheme", summary="Latest", benefits="₹2,000 verified assistance.", required_documents=["Identity Card", "Bank Passbook"], category=category, source=source, status="ACTIVE")
        for index, scheme in enumerate([older, latest]):
            document = Document.objects.create(title=f"Document {index}", scheme=scheme, source=source, language="en", version=1, status="VERIFIED")
            DocumentChunk.objects.create(document=document, chunk_index=0, page_number=1, content=scheme.summary)

    def test_recognizes_recent_catalogue_addition_question(self):
        self.assertTrue(is_recently_added_scheme_question("Which scheme is recently added?"))

    def test_does_not_confuse_government_launch_with_catalogue_addition(self):
        self.assertFalse(is_recently_added_scheme_question("Which government scheme was recently launched?"))

    def test_recent_answer_uses_database_order_and_explains_scope(self):
        answer, matches, web = build_answer("Which scheme is recently added?", "en")
        self.assertIn("Latest Imported Scheme", answer)
        self.assertIn("catalogue-addition date", answer)
        self.assertNotIn("Older Scheme", answer)
        self.assertEqual(len(matches), 1)
        self.assertEqual(web, [])

    def test_corrected_document_intent_controls_final_response(self):
        answer, matches, web = build_answer("latest imported scheme dcoument", "en")
        self.assertEqual(answer, "- Identity Card\n- Bank Passbook")
        self.assertEqual(len(matches), 1)
        self.assertEqual(web, [])

    def test_benefit_amount_response_omits_unrequested_sections(self):
        answer, matches, web = build_answer("How much money will I get from Latest Imported Scheme?", "en")
        self.assertIn("What it offers: ₹2,000 verified assistance.", answer)
        self.assertNotIn("What it is:", answer)
        self.assertNotIn("Who may qualify:", answer)
        self.assertEqual({match[1].document.scheme.name for match in matches}, {"Latest Imported Scheme"})
        self.assertEqual(web, [])


class MessageEditingTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user("editor", password="SafePass123!")
        self.client.force_authenticate(self.user)
        self.conversation = Conversation.objects.create(user=self.user, title="Original")
        self.user_message = Message.objects.create(conversation=self.conversation, role="user", content="Original question")
        Message.objects.create(conversation=self.conversation, role="assistant", content="Original answer")

    @patch("chat.views.build_answer", return_value=("Regenerated answer", [], []))
    def test_edit_replaces_user_message_and_removes_later_branch(self, _build_answer):
        response = self.client.post("/api/chat/", {"message": "Edited question", "edit_message_id": self.user_message.id}, format="json")
        self.assertEqual(response.status_code, 200)
        self.user_message.refresh_from_db()
        self.assertEqual(self.user_message.content, "Edited question")
        self.assertEqual(list(self.conversation.messages.values_list("role", "content")),
                         [("user", "Edited question"), ("assistant", "Regenerated answer")])
        self.assertEqual(response.data["user_message"]["id"], self.user_message.id)

    @patch("chat.views.build_answer", return_value=("Answer", [], []))
    def test_user_cannot_edit_another_users_message(self, _build_answer):
        other = User.objects.create_user("other-editor", password="SafePass123!")
        conversation = Conversation.objects.create(user=other)
        message = Message.objects.create(conversation=conversation, role="user", content="Private")
        response = self.client.post("/api/chat/", {"message": "Changed", "edit_message_id": message.id}, format="json")
        self.assertEqual(response.status_code, 404)
