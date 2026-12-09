from django.core.management.base import BaseCommand

from masar.core.rls import enable_rls_on_public_tables


class Command(BaseCommand):
    help = "Enable Row Level Security on every table in the public schema (Supabase)."

    def add_arguments(self, parser):
        parser.add_argument("--database", default="default")

    def handle(self, *args, **options):
        if enable_rls_on_public_tables(options["database"]):
            self.stdout.write(self.style.SUCCESS("RLS enabled on all public tables."))
        else:
            self.stdout.write("Skipped: database is not PostgreSQL.")
