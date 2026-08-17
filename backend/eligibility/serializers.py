from rest_framework import serializers

class EligibilityRequestSerializer(serializers.Serializer):
    age = serializers.IntegerField(required=False, min_value=0, max_value=120)
    state = serializers.CharField(required=False, allow_blank=True)
    occupation = serializers.CharField(required=False, allow_blank=True)
    education = serializers.CharField(required=False, allow_blank=True)
    annual_income = serializers.DecimalField(required=False, max_digits=12, decimal_places=2, min_value=0)
    category = serializers.CharField(required=False, allow_blank=True)
    gender = serializers.CharField(required=False, allow_blank=True)
    purpose = serializers.CharField(required=False, allow_blank=True)

