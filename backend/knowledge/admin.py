from django.contrib import admin
from .models import AuditLog, Document, DocumentChunk
admin.site.register([Document, DocumentChunk, AuditLog])

# Register your models here.
