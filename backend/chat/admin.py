from django.contrib import admin
from .models import Citation, Conversation, Message
admin.site.register([Conversation, Message, Citation])

# Register your models here.
