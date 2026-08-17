from django.contrib.auth.models import User
from rest_framework.test import APITestCase
from schemes.models import GovernmentSource, Scheme, SchemeCategory
from .models import EligibilityRule

class EligibilityTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user("test", password="SafePass123!")
        self.client.force_authenticate(self.user)
        source = GovernmentSource.objects.create(name="Test authority", department="Test", official_url="https://example.gov.in")
        category = SchemeCategory.objects.create(name="Education", slug="education")
        self.scheme = Scheme.objects.create(name="Test verified scheme", slug="test-scheme", summary="For tests only", category=category, source=source, status="ACTIVE")
        EligibilityRule.objects.create(scheme=self.scheme, field="age", operator="lte", value=25, description="Age must be 25 or below")
    def test_deterministic_eligibility(self):
        data = self.client.post("/api/eligibility/check/", {"age": 22}, format="json").data
        self.assertEqual(data["results"][0]["status"], "POTENTIALLY_ELIGIBLE")
        self.assertGreater(data["results"][0]["match_score"], 60)
        self.assertIn("application_checklist", data["results"][0])
    def test_missing_information(self):
        data = self.client.post("/api/eligibility/check/", {}, format="json").data
        self.assertEqual(data["results"][0]["status"], "MORE_INFORMATION_REQUIRED")
