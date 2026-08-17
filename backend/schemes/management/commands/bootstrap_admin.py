import os
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError

class Command(BaseCommand):
    help = "Create or update the initial administrator from environment variables."
    def handle(self, *args, **options):
        username, password = os.getenv("ADMIN_USERNAME"), os.getenv("ADMIN_PASSWORD")
        if not username or not password: raise CommandError("Set ADMIN_USERNAME and ADMIN_PASSWORD first.")
        user, _ = User.objects.get_or_create(username=username, defaults={"email": os.getenv("ADMIN_EMAIL", "")})
        user.is_staff = user.is_superuser = True
        user.set_password(password)
        user.save()
        self.stdout.write(self.style.SUCCESS(f"Administrator '{username}' is ready."))

