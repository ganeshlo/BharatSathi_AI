from rest_framework import serializers
from .models import Document, DocumentChunk

class ChunkSerializer(serializers.ModelSerializer):
    class Meta: model = DocumentChunk; fields = ["id", "chunk_index", "page_number", "content", "metadata"]
class DocumentSerializer(serializers.ModelSerializer):
    chunk_count = serializers.IntegerField(source="chunks.count", read_only=True)
    class Meta:
        model = Document
        fields = ["id", "title", "scheme", "source", "file", "source_url", "language", "version", "status", "checksum",
                  "last_verified_date", "processing_error", "chunk_count", "created_at", "updated_at"]
        read_only_fields = ["status", "checksum", "processing_error", "uploaded_by"]
    def validate_file(self, value):
        if not value.name.lower().endswith((".pdf", ".txt")): raise serializers.ValidationError("Only PDF and TXT files are supported.")
        if value.size > 10 * 1024 * 1024: raise serializers.ValidationError("Maximum file size is 10 MB.")
        return value

