from datetime import timedelta
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth.models import User
from core.models import *

TREE = {"WordPress": ["Plugin Development", "Theme Customisation", "WooCommerce"],
        "Python": ["Django", "FastAPI", "Data Engineering"], "Java": ["Spring Boot", "Microservices", "Android"]}
# name, sub-category, skill, city, country, spoken, rate, completed, plan
PEOPLE = [("Asha Rao", "Python", "Django", "Bengaluru", "India", "English, Kannada", 20, 0, ""),
    ("Tom Reed", "WordPress", "WooCommerce", "Leeds", "UK", "English", 40, 0, ""),
    ("Ravi Kumar", "Java", "Spring Boot", "Pune", "India", "English, Hindi", 45, 2, "verified"),
    ("Lina Haddad", "WordPress", "Plugin Development", "Amman", "Jordan", "English, Arabic", 60, 4, "verified"),
    ("Maya Chen", "Python", "FastAPI", "Singapore", "Singapore", "English, Mandarin", 90, 8, "premium"),
    ("Jon Silva", "Java", "Microservices", "Lisbon", "Portugal", "English, Portuguese", 120, 20, "premium"),
    ("Neha Shah", "Python", "Data Engineering", "Mumbai", "India", "English, Hindi", 150, 30, "exclusive"),
    ("Sam Okoro", "Java", "Android", "Lagos", "Nigeria", "English", 220, 40, "exclusive")]

class Command(BaseCommand):
    def handle(self, *a, **kw):
        if not settings.DEBUG: raise CommandError("Seed data is for test sites only.")
        root = Category.objects.get_or_create(name="Consultants", parent=None)[0]
        cats = {}
        for name, subs in TREE.items():
            cats[name] = Category.objects.get_or_create(name=name, parent=root)[0]
            for s in subs: Category.objects.get_or_create(name=s, parent=cats[name])
        def make(username, name, **kw):
            first, last = name.split(" ", 1)
            u, new = User.objects.get_or_create(username=username, defaults={"first_name": first, "last_name": last, "email": f"{username}@example.com"})
            if new:
                u.set_password("Test@12345"); u.save()
            return Profile.objects.update_or_create(user=u, defaults=kw)[0]
        for name, cat, skill, city, country, spoken, rate, done, plan in PEOPLE:
            p = make(name.split()[0].lower(), name, role="consultant", headline=f"{skill} consultant", skills=f"{cat}, {skill}",
                     programming_languages=cat, city=city, country=country, spoken_languages=spoken, hourly_rate=rate,
                     completed_projects=done, plan=plan, paid_until=today() + timedelta(days=30) if plan else None, working_hours="Mon–Fri, 10:00–18:00")
            p.categories.set([cats[cat], Category.objects.get(name=skill)])
        for i, plan in enumerate(["", "cverified", "business", "enterprise"], 1):
            make(f"client{i}", f"Test Client{i}", role="client", plan=plan, company=f"Test Company {i}",
                 company_verified=bool(plan), paid_until=today() + timedelta(days=30) if plan else None)
