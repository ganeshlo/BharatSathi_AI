from django.conf import settings
from django.db import models
from knowledge.models import DocumentChunk
from schemes.models import Scheme

class Conversation(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="conversations")
    title = models.CharField(max_length=160, default="New conversation")
    language = models.CharField(max_length=10, default="en")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

class Message(models.Model):
    ROLES = [("user", "User"), ("assistant", "Assistant")]
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="messages")
    role = models.CharField(max_length=10, choices=ROLES)
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

class Citation(models.Model):
    message = models.ForeignKey(Message, on_delete=models.CASCADE, related_name="citations")
    chunk = models.ForeignKey(DocumentChunk, null=True, blank=True, on_delete=models.PROTECT)
    label = models.CharField(max_length=250)
    quote = models.TextField(blank=True)
    url = models.URLField(blank=True)
    source_title = models.CharField(max_length=300, blank=True)
    retrieved_at = models.DateTimeField(null=True, blank=True)

class MessageScheme(models.Model):
    message = models.ForeignKey(Message, on_delete=models.CASCADE, related_name="scheme_matches")
    scheme = models.ForeignKey(Scheme, on_delete=models.CASCADE)
    relevance = models.FloatField(default=0)
