from rest_framework import serializers
from .models import Feedback
class FeedbackSerializer(serializers.ModelSerializer):
    class Meta:
        model = Feedback; fields = ["id", "message", "rating", "comment", "created_at"]
        read_only_fields = ["id", "created_at"]
    def validate_rating(self, value):
        if not 1 <= value <= 5: raise serializers.ValidationError("Rating must be between 1 and 5.")
        return value
    def validate_message(self, value):
        request = self.context.get("request")
        if value and request and value.conversation.user_id != request.user.id:
            raise serializers.ValidationError("You can only review answers from your own conversations.")
        return value
