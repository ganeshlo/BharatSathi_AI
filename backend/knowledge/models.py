from django.conf import settings
from django.db import models
from pgvector.django import VectorField
from schemes.models import GovernmentSource, Scheme

class Document(models.Model):
    STATUS = [(x, x.title()) for x in ["UPLOADED", "PROCESSING", "PROCESSED", "VERIFIED", "FAILED", "ARCHIVED"]]
    title = models.CharField(max_length=250)
    scheme = models.ForeignKey(Scheme, on_delete=models.CASCADE, related_name="documents", null=True, blank=True)
    source = models.ForeignKey(GovernmentSource, on_delete=models.PROTECT, related_name="documents")
    file = models.FileField(upload_to="government-documents/%Y/%m/")
    source_url = models.URLField(blank=True)
    language = models.CharField(max_length=10, default="en")
    version = models.PositiveIntegerField(default=1)
    status = models.CharField(max_length=12, choices=STATUS, default="UPLOADED")
    checksum = models.CharField(max_length=64, blank=True, db_index=True)
    last_verified_date = models.DateField(null=True, blank=True)
    processing_error = models.TextField(blank=True)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["source", "title", "version"], name="unique_document_version")]

class DocumentChunk(models.Model):
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="chunks")
    chunk_index = models.PositiveIntegerField()
    page_number = models.PositiveIntegerField(null=True, blank=True)
    content = models.TextField()
    embedding = VectorField(dimensions=384, null=True, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["document", "chunk_index"], name="unique_document_chunk")]
        indexes = [models.Index(fields=["document", "page_number"])]

class AuditLog(models.Model):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=100)
    object_type = models.CharField(max_length=80)
    object_id = models.CharField(max_length=80, blank=True)
    details = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

