from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

User = get_user_model()


class Command(BaseCommand):
    help = "Promote an existing account to the Django admin role by email."

    def add_arguments(self, parser):
        parser.add_argument("--email", required=True, help="Email address of the existing account to promote.")

    def handle(self, *args, **options):
        email = options["email"].strip().lower()
        user = User.objects.filter(email__iexact=email).first()
        if user is None:
            raise CommandError("No existing account matches that email address.")
        user.is_staff = True
        user.is_active = True
        user.save(update_fields=["is_staff", "is_active"])
        self.stdout.write(self.style.SUCCESS(f"Admin access enabled for {user.email}."))
