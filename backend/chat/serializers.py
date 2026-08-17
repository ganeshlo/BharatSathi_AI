from rest_framework import serializers
from users.models import UserProfile
from .models import Citation, Conversation, Message

class CitationSerializer(serializers.ModelSerializer):
    document_title = serializers.SerializerMethodField()
    page_number = serializers.SerializerMethodField()
    source_url = serializers.SerializerMethodField()
    source_type = serializers.SerializerMethodField()
    def get_document_title(self, obj): return obj.chunk.document.title if obj.chunk_id else obj.source_title
    def get_page_number(self, obj): return obj.chunk.page_number if obj.chunk_id else None
    def get_source_url(self, obj): return obj.chunk.document.source_url if obj.chunk_id else obj.url
    def get_source_type(self, obj): return "knowledge_base" if obj.chunk_id else "official_web"
    class Meta: model = Citation; fields = ["id", "label", "quote", "document_title", "page_number", "source_url", "source_type"]
class MessageSerializer(serializers.ModelSerializer):
    citations = CitationSerializer(many=True, read_only=True)
    class Meta: model = Message; fields = ["id", "role", "content", "citations", "created_at"]
class ConversationSerializer(serializers.ModelSerializer):
    messages = MessageSerializer(many=True, read_only=True)
    class Meta: model = Conversation; fields = ["id", "title", "language", "created_at", "updated_at", "messages"]

class ChatRequestSerializer(serializers.Serializer):
    message = serializers.CharField(max_length=4000)
    conversation_id = serializers.IntegerField(required=False)
    edit_message_id = serializers.IntegerField(required=False)
    language = serializers.ChoiceField(choices=[code for code, _ in UserProfile.LANGUAGES], required=False)
