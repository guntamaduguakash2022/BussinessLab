from datetime import timedelta
from django.core.management.base import BaseCommand
from core.models import Profile, today
from core.services import email

class Command(BaseCommand):
    help = "Run once a day"
    def handle(self, *a, **kw):
        for days in (7, 1):
            for p in Profile.objects.filter(paid_until=today() + timedelta(days=days)).exclude(plan=""):
                email(p, "Your plan ends soon", f"Your {p.badge} plan ends on {p.paid_until}. Renew from the Plans page.")
        for p in Profile.objects.filter(paid_until__lte=today()).exclude(plan=""):
            p.plan = ""
            p.save()
            email(p, "You are now on the free plan", "Your account and profile data are unchanged.")
