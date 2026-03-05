"""
Management command: python manage.py setup_demo

Creates a superuser (admin/admin) and loads sample house fixtures
so you can demo PataBoma immediately after cloning.
"""
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = 'Create demo superuser and load sample house data'

    def handle(self, *args, **options):
        User = get_user_model()

        # Create superuser if it doesn't exist
        if not User.objects.filter(username='admin').exists():
            User.objects.create_superuser(
                username='admin',
                email='admin@pataboma.co.ke',
                password='admin',
            )
            self.stdout.write(self.style.SUCCESS('✓ Superuser created: admin / admin'))
        else:
            self.stdout.write(self.style.WARNING('  Superuser "admin" already exists – skipping.'))

        # Load fixtures
        call_command('loaddata', 'sample_houses', verbosity=0)
        self.stdout.write(self.style.SUCCESS('✓ Sample house data loaded (5 listings).'))

        self.stdout.write(
            self.style.SUCCESS(
                '\n🏠 PataBoma demo is ready!\n'
                '   Admin panel : http://127.0.0.1:8000/admin/\n'
                '   USSD endpoint: http://127.0.0.1:8000/ussd/\n'
                '   Login: admin / admin\n'
            )
        )
