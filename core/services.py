from datetime import timedelta
from django.conf import settings
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.db.models import Q
from .models import *

BRACKETS = {"u25": (0, 24), "25-50": (25, 50), "50-100": (51, 100), "100-200": (101, 199), "200+": (200, 10**6)}
BRACKET_CHOICES = [("", "Any budget"), ("u25", "Under $25"), ("25-50", "$25–$50"), ("50-100", "$50–$100"), ("100-200", "$100–$200"), ("200+", "$200 and above")]

def email(profile, subject, body):
    if profile.user.email:
        send_mail(subject, body, None, [profile.user.email], fail_silently=True,
                  html_message=render_to_string("email.html", {"subject": subject, "body": body, "name": profile}))

def consultants():
    return Profile.objects.filter(role="consultant", user__is_active=True).select_related("user")

def match(client, skill, budget="", language="", location="", available=False, limit=None):
    """Plan tier first, then how well skill, budget, language, location and availability fit."""
    words = [w.strip().lower() for w in skill.split(",") if w.strip()]
    lo, hi = BRACKETS.get(budget, (0, 10**6))
    out = []
    for c in consultants():
        have = f"{c.skills},{c.programming_languages}".lower()
        hits = sum(w in have for w in words)
        if words and not hits: continue
        score = hits * 3 + (lo <= c.hourly_rate <= hi) + bool(language and language.lower() in c.spoken_languages.lower()) \
            + bool(location and location.lower() in f"{c.city} {c.country}".lower()) + bool(available and c.available)
        out.append((RANK[c.active_plan], score, c.pk, c))
    out.sort(key=lambda t: t[:3], reverse=True)
    return [t[3] for t in out[:limit or (5 if client.active_plan == "enterprise" else 3)]]

def make_lead(client, consultant, summary, **kw):
    lead = Lead.objects.create(client=client, consultant=consultant, summary=summary, **kw)
    email(consultant, "You have a new lead", "Sign in to your dashboard to view it.")
    return lead

def fulfil(p):
    """Apply a paid Payment exactly once."""
    if not Payment.objects.filter(pk=p.pk, done=False).update(done=True): return
    me = p.profile
    if p.kind == "plan":
        slug, cycle = p.ref.split(":")
        base = me.paid_until if me.plan == slug and me.paid_until and me.paid_until > today() else today()
        me.plan, me.paid_until = slug, base + timedelta(days=365 if cycle == "yearly" else 30)
    elif p.kind == "feature":
        me.featured_until = max(me.featured_until or today(), today()) + timedelta(days=30)
    elif p.kind == "lead":
        Lead.objects.filter(pk=p.ref, consultant=me).update(unlocked=True)
    elif p.kind == "project":
        Project.objects.filter(pk=p.ref, client=me).update(live=True, expires=today() + timedelta(days=30))
    elif p.kind == "booking":
        slot = Slot.objects.get(pk=p.ref)
        b, new = Booking.objects.get_or_create(slot=slot, defaults={"client": me, "consultant": slot.consultant, "title": f"{slot.minutes}-minute consultation"})
        if not new and b.client_id != me.pk:
            email(me, "Slot already taken", "Contact us for a refund of this payment.")
            return
        for who in (me, slot.consultant):
            email(who, "Booking confirmed", f"{b.title} on {slot.start:%d %b %Y, %H:%M} UTC.")
    me.save()
    email(me, "Payment received", f"We received ${p.usd}.")
