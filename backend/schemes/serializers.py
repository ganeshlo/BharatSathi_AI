from rest_framework import serializers
from eligibility.models import EligibilityRule
from .models import GovernmentSource, Scheme, SchemeCategory

class SourceSerializer(serializers.ModelSerializer):
    class Meta: model = GovernmentSource; fields = "__all__"
class CategorySerializer(serializers.ModelSerializer):
    class Meta: model = SchemeCategory; fields = ["id", "name", "slug"]
class RuleSerializer(serializers.ModelSerializer):
    class Meta: model = EligibilityRule; fields = ["id", "field", "operator", "value", "description", "source_page", "required"]
class SchemeSerializer(serializers.ModelSerializer):
    category = CategorySerializer(read_only=True)
    source = SourceSerializer(read_only=True)
    eligibility_rules = RuleSerializer(many=True, read_only=True)
    class Meta:
        model = Scheme
        fields = ["id", "name", "slug", "summary", "benefits", "application_process", "required_documents", "state",
                  "category", "source", "status", "last_verified_at", "eligibility_rules", "updated_at"]

class SchemeSearchSerializer(serializers.Serializer):
    query = serializers.CharField(max_length=500)
