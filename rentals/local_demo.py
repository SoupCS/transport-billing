"""Start a loopback-only demonstration with a disposable database."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.http import HttpResponseForbidden

DEMO_USERNAME = "local-demo-operator"


class LocalDemoOperator:
    """Use the seeded operator for rental pages in the isolated demo."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view_func, view_args, view_kwargs):
        if request.META.get("REMOTE_ADDR") != "127.0.0.1":
            return HttpResponseForbidden()
        if request.resolver_match.namespace == "rentals" and not request.user.is_authenticated:
            request.user = get_user_model().objects.get(username=DEMO_USERNAME)
            request.local_rental_demo = True
        return None


def main():
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "rental_site.settings")
    os.environ["DJANGO_DEBUG"] = "1"

    with TemporaryDirectory(prefix="transport-rental-demo-") as directory:
        os.environ["RENTAL_DB"] = str(Path(directory) / "demo.sqlite3")

        import django

        django.setup()

        from django.contrib.auth.models import Permission
        from rentals.models import Transport

        settings.MIDDLEWARE = [*settings.MIDDLEWARE, "rentals.local_demo.LocalDemoOperator"]
        call_command("migrate", interactive=False, verbosity=0)
        operator = get_user_model().objects.create_user(username=DEMO_USERNAME, is_staff=True)
        operator.user_permissions.set(Permission.objects.filter(content_type__app_label="rentals"))

        Transport.objects.bulk_create([
            Transport(serial_number="SC-01", vehicle_type=Transport.Type.SCOOTER),
            Transport(serial_number="BK-01", vehicle_type=Transport.Type.BIKE),
            Transport(serial_number="EB-01", vehicle_type=Transport.Type.EBIKE),
        ])
        call_command("runserver", "127.0.0.1:8000", use_reloader=False)


if __name__ == "__main__":
    main()
