from django.contrib.auth.models import User
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver

class UserProfile(models.Model):
    LANGUAGES = [
        ("en", "English"), ("as", "Assamese"), ("bn", "Bengali"), ("brx", "Bodo"),
        ("doi", "Dogri"), ("gu", "Gujarati"), ("hi", "Hindi"), ("kn", "Kannada"),
        ("ks", "Kashmiri"), ("kok", "Konkani"), ("mai", "Maithili"), ("ml", "Malayalam"),
        ("mni", "Manipuri"), ("mr", "Marathi"), ("ne", "Nepali"), ("or", "Odia"),
        ("pa", "Punjabi"), ("sa", "Sanskrit"), ("sat", "Santali"), ("sd", "Sindhi"),
        ("ta", "Tamil"), ("te", "Telugu"), ("ur", "Urdu"),
    ]
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    full_name = models.CharField(max_length=150, blank=True)
    age = models.PositiveSmallIntegerField(null=True, blank=True)
    state = models.CharField(max_length=80, blank=True)
    district = models.CharField(max_length=100, blank=True)
    occupation = models.CharField(max_length=100, blank=True)
    education = models.CharField(max_length=120, blank=True)
    annual_income = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    category = models.CharField(max_length=50, blank=True)
    gender = models.CharField(max_length=30, blank=True)
    language = models.CharField(max_length=5, choices=LANGUAGES, default="en")
    updated_at = models.DateTimeField(auto_now=True)

@receiver(post_save, sender=User)
def ensure_profile(sender, instance, created, **kwargs):
    if created:
        UserProfile.objects.create(user=instance)
