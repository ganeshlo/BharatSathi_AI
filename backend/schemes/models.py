from django.db import models

class SchemeCategory(models.Model):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(unique=True)
    def __str__(self): return self.name

class GovernmentSource(models.Model):
    name = models.CharField(max_length=200)
    department = models.CharField(max_length=200)
    official_url = models.URLField()
    is_official = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    def __str__(self): return self.name

class Scheme(models.Model):
    STATUS = [("DRAFT", "Draft"), ("ACTIVE", "Active"), ("ARCHIVED", "Archived")]
    name = models.CharField(max_length=250)
    slug = models.SlugField(unique=True)
    summary = models.TextField()
    benefits = models.TextField(blank=True)
    application_process = models.TextField(blank=True)
    required_documents = models.JSONField(default=list, blank=True)
    state = models.CharField(max_length=80, blank=True, help_text="Blank means national")
    category = models.ForeignKey(SchemeCategory, on_delete=models.PROTECT, related_name="schemes")
    source = models.ForeignKey(GovernmentSource, on_delete=models.PROTECT, related_name="schemes")
    status = models.CharField(max_length=10, choices=STATUS, default="DRAFT")
    last_verified_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        indexes = [models.Index(fields=["status", "state"]), models.Index(fields=["name"])]
    def __str__(self): return self.name

