from rest_framework import generics
from .models import Feedback
from .serializers import FeedbackSerializer
class FeedbackCreate(generics.CreateAPIView):
    queryset, serializer_class = Feedback.objects.all(), FeedbackSerializer
    def perform_create(self, serializer): serializer.save(user=self.request.user)

