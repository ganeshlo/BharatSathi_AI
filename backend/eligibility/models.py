from django.db import models
from schemes.models import Scheme

class EligibilityRule(models.Model):
    OPERATORS = [(x, x) for x in ["eq", "neq", "gte", "lte", "in", "contains"]]
    scheme = models.ForeignKey(Scheme, on_delete=models.CASCADE, related_name="eligibility_rules")
    field = models.CharField(max_length=50)
    operator = models.CharField(max_length=10, choices=OPERATORS)
    value = models.JSONField()
    description = models.CharField(max_length=300)
    source_page = models.PositiveIntegerField(null=True, blank=True)
    required = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

