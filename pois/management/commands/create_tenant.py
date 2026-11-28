"""Create a tenant and print its API key (shown once here; it is also visible in the admin)."""
from django.core.management.base import BaseCommand, CommandError

from pois.models import Tenant


class Command(BaseCommand):
    help = "Create a tenant and print its API key"

    def add_arguments(self, parser):
        parser.add_argument("slug")
        parser.add_argument("--name", default="")

    def handle(self, *args, **options):
        slug = options["slug"]
        if Tenant.objects.filter(slug=slug).exists():
            raise CommandError(f"Tenant {slug!r} already exists")
        tenant = Tenant.objects.create(slug=slug, name=options["name"] or slug.replace("-", " ").title())
        self.stdout.write(f"{tenant.slug}: {tenant.api_key}")
