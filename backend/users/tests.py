from django.urls import reverse
from rest_framework.test import APITestCase

class AuthenticationTests(APITestCase):
    def test_register_login_and_profile(self):
        response = self.client.post("/api/auth/register/", {"username": "asha", "email": "a@example.com", "password": "SafePass123!", "full_name": "Asha"})
        self.assertEqual(response.status_code, 201)
        token = self.client.post("/api/auth/login/", {"username": "asha", "password": "SafePass123!"}).data["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        self.assertEqual(self.client.get("/api/users/me/").data["profile"]["full_name"], "Asha")
        self.assertEqual(self.client.put("/api/users/profile/", {"state": "Karnataka", "language": "kn"}, format="json").status_code, 200)

    def test_user_can_export_personal_data(self):
        self.client.post("/api/auth/register/", {"username": "exporter", "password": "SafePass123!"})
        token = self.client.post("/api/auth/login/", {"username": "exporter", "password": "SafePass123!"}).data["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        response = self.client.get("/api/users/export/?format=json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["account"]["username"], "exporter")
        self.assertIn("conversations", response.data)

    def test_user_can_export_personal_data_as_pdf(self):
        self.client.post("/api/auth/register/", {"username": "pdf-exporter", "password": "SafePass123!"})
        token = self.client.post("/api/auth/login/", {"username": "pdf-exporter", "password": "SafePass123!"}).data["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        response = self.client.get("/api/users/export/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertTrue(response.content.startswith(b"%PDF"))
        self.assertIn("BharatSathi_My_Data.pdf", response["Content-Disposition"])

    def test_account_deletion_requires_current_password(self):
        self.client.post("/api/auth/register/", {"username": "delete-me", "password": "SafePass123!"})
        token = self.client.post("/api/auth/login/", {"username": "delete-me", "password": "SafePass123!"}).data["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        self.assertEqual(self.client.post("/api/users/delete-account/", {"password": "wrong"}).status_code, 400)
        self.assertEqual(self.client.post("/api/users/delete-account/", {"password": "SafePass123!"}).status_code, 204)
