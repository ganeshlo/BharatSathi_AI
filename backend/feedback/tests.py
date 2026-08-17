from django.contrib.auth.models import User
from rest_framework.test import APITestCase
from chat.models import Conversation, Message

class FeedbackSecurityTests(APITestCase):
    def setUp(self):
        self.owner = User.objects.create_user("owner", password="SafePass123!")
        self.other = User.objects.create_user("other", password="SafePass123!")
        conversation = Conversation.objects.create(user=self.owner)
        self.message = Message.objects.create(conversation=conversation, role="assistant", content="Verified answer")

    def test_user_can_review_own_answer(self):
        self.client.force_authenticate(self.owner)
        self.assertEqual(self.client.post("/api/feedback/", {"message": self.message.id, "rating": 5}).status_code, 201)

    def test_user_cannot_review_another_users_answer(self):
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.post("/api/feedback/", {"message": self.message.id, "rating": 1}).status_code, 400)
