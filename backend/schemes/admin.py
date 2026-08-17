from django.contrib import admin
from .models import GovernmentSource, Scheme, SchemeCategory
admin.site.register([GovernmentSource, Scheme, SchemeCategory])

# Register your models here.
