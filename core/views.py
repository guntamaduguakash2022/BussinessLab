from datetime import timedelta
from functools import wraps
import zoneinfo
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.core.mail import send_mail
from django.db.models import Q
from django.http import Http404
from django.shortcuts import render, redirect, get_object_or_404 as get
from django.utils import timezone
from django.views.decorators.http import require_POST
from .models import *
from .forms import *
from .services import *

class ProfileMiddleware:
    def __init__(self, nxt): self.nxt = nxt
    def __call__(self, r):
        r.profile = Profile.objects.filter(user=r.user).first() if r.user.is_authenticated else None
        try: timezone.activate(zoneinfo.ZoneInfo(r.profile.timezone))
        except Exception: timezone.deactivate()
        return self.nxt(r)

def banners(r): return {"banners": Banner.objects.filter(active=True)[:2], "me": getattr(r, "profile", None)}

def need(role=None):
    def deco(f):
        @wraps(f)
        @login_required
        def view(r, *a, **kw):
            if not r.profile or (role and r.profile.role != role):
                messages.error(r, f"Sign in with a {role or 'member'} account to use that page.")
                return redirect("home")
            return f(r, *a, **kw)
        return view
    return deco

def form_page(r, title, form, button="Save", note=""):
    return render(r, "form.html", {"title": title, "form": form, "button": button, "note": note})

def pay(r, kind, ref, usd):
    p = Payment.objects.create(profile=r.profile, kind=kind, ref=str(ref), usd=usd)
    back = r.build_absolute_uri(f"/paid/{p.pk}/")
    india = r.profile.country.strip().lower() == "india"
    if india and settings.RAZORPAY_ID:
        import razorpay
        link = razorpay.Client(auth=(settings.RAZORPAY_ID, settings.RAZORPAY_SECRET)).payment_link.create(
            {"amount": usd * settings.USD_INR * 100, "currency": "INR", "description": kind, "callback_url": back, "callback_method": "get"})
        p.gateway_id, url = link["id"], link["short_url"]
    elif not india and settings.STRIPE_KEY:
        import stripe
        s = stripe.checkout.Session.create(api_key=settings.STRIPE_KEY, mode="payment", success_url=back, cancel_url=r.build_absolute_uri("/dashboard/"),
            line_items=[{"quantity": 1, "price_data": {"currency": "usd", "unit_amount": usd * 100, "product_data": {"name": kind}}}])
        p.gateway_id, url = s.id, s.url
    elif settings.DEBUG:
        fulfil(p)
        messages.warning(r, "Simulated payment: no gateway test key is set.")
        return redirect("dashboard")
    else:
        messages.error(r, "Payments are not configured.")
        return redirect("dashboard")
    p.save()
    return redirect(url)

@need()
def paid(r, pk):
    p = get(Payment, pk=pk, profile=r.profile)
    if not p.done and p.gateway_id:
        if p.gateway_id.startswith("plink_"):
            import razorpay
            ok = razorpay.Client(auth=(settings.RAZORPAY_ID, settings.RAZORPAY_SECRET)).payment_link.fetch(p.gateway_id)["status"] == "paid"
        else:
            import stripe
            ok = stripe.checkout.Session.retrieve(p.gateway_id, api_key=settings.STRIPE_KEY).payment_status == "paid"
        if ok:
            fulfil(p)
            messages.success(r, "Payment complete.")
        else:
            messages.error(r, "Payment not completed.")
    return redirect("dashboard")

def home(r):
    since = timezone.now() - timedelta(days=30)
    return render(r, "home.html", {
        "new": consultants().filter(user__date_joined__gte=since).order_by("-user__date_joined")[:30],
        "featured": consultants().filter(Q(featured_until__gte=today()) | Q(plan="exclusive", paid_until__gt=today())),
        "cats": Category.objects.filter(parent__parent=None, parent__isnull=False)})

def listing(r):
    g, qs = r.GET, consultants()
    if g.get("q"): qs = qs.filter(Q(skills__icontains=g["q"]) | Q(programming_languages__icontains=g["q"]) | Q(headline__icontains=g["q"]) | Q(user__first_name__icontains=g["q"]))
    if g.get("language"): qs = qs.filter(spoken_languages__icontains=g["language"])
    if g.get("location"): qs = qs.filter(Q(city__icontains=g["location"]) | Q(country__icontains=g["location"]))
    if g.get("budget") in BRACKETS: qs = qs.filter(hourly_rate__range=BRACKETS[g["budget"]])
    if g.get("available"): qs = qs.filter(available=True)
    if g.get("category", "").isdigit(): qs = qs.filter(categories__in=get(Category, pk=g["category"]).tree()).distinct()
    people = [c for c in qs if not g.get("plan") or c.active_plan == g["plan"]]
    people.sort(key=lambda c: RANK[c.active_plan], reverse=True)
    return render(r, "list.html", {"people": people, "g": g, "budgets": BRACKET_CHOICES, "plans": CONSULTANT_PLANS.items(), "cats": Category.objects.all()})

def detail(r, pk):
    c = get(consultants(), pk=pk)
    me = r.profile
    return render(r, "detail.html", {"c": c, "chat": me and can_chat(me, c),
        "slots": Slot.objects.filter(consultant=c, start__gt=timezone.now(), booking=None).order_by("start"),
        "reviews": Review.objects.filter(booking__consultant=c)})

def signup(r):
    f = Signup(r.POST or None)
    if f.is_valid():
        u = f.save()
        p = Profile.objects.create(user=u, role=f.cleaned_data["role"], country=f.cleaned_data["country"])
        login(r, u)
        email(p, "Welcome", "Your account is ready. Complete your profile next.")
        return redirect("edit")
    return form_page(r, "Create your account", f, "Create account")

@need()
def edit(r):
    f = profile_form(r.profile)(r.POST or None, instance=r.profile)
    if f.is_valid():
        f.save()
        return redirect("dashboard")
    return form_page(r, "Your profile", f)

@need()
def dashboard(r):
    me = r.profile
    leads = list(me.leads.all().order_by("-created"))
    for l in leads: l.open = l.free or l.unlocked or me.lead_price == 0
    books = Booking.objects.filter(Q(client=me) | Q(consultant=me)).order_by("-pk")
    others = [p for p in Profile.objects.exclude(role=me.role) if can_chat(me, p)]
    return render(r, "dashboard.html", {"leads": leads, "books": books, "chats": others, "projects": Project.objects.filter(client=me)})

def plans(r):
    me = r.profile
    def rows(d): return [{"slug": k, "name": v[0], "m": v[1], "y": v[2], "tier": RANK.get(k)} for k, v in d.items()]
    return render(r, "plans.html", {"sets": [("For consultants", "consultant", rows(CONSULTANT_PLANS)), ("For clients", "client", rows(CLIENT_PLANS))]})

@need()
@require_POST
def buy(r, slug, cycle):
    me = r.profile
    if slug not in me.plans or cycle not in ("monthly", "yearly") or not me.plans[slug][1]: raise Http404
    if me.is_consultant and RANK[slug] > me.eligible_tier:
        messages.error(r, "Your completed-project count does not qualify for that tier yet.")
        return redirect("plans")
    return pay(r, "plan", f"{slug}:{cycle}", me.plans[slug][1 if cycle == "monthly" else 2])

@need("consultant")
@require_POST
def feature(r): return pay(r, "feature", "", 50)

@need("consultant")
@require_POST
def unlock(r, pk):
    l = get(Lead, pk=pk, consultant=r.profile)
    if l.free or l.unlocked or not r.profile.lead_price: return redirect("dashboard")
    return pay(r, "lead", pk, r.profile.lead_price)

def projects(r):
    live = Project.objects.filter(live=True, expires__gte=today()).order_by("-featured", "-pk")
    return render(r, "projects.html", {"projects": live})

@need("consultant")
@require_POST
def interest(r, pk):
    pr = get(Project, pk=pk, live=True, expires__gte=today())
    if not Lead.objects.filter(project=pr, consultant=r.profile).exists():
        Lead.objects.create(client=pr.client, consultant=r.profile, project=pr, summary=f"{pr.title}: {pr.description}")
    return redirect("dashboard")

@need("client")
def post_project(r):
    me, f = r.profile, ProjectForm(r.POST or None)
    if f.is_valid():
        free = me.active_plan == "free"
        active = Project.objects.filter(client=me, live=True, expires__gte=today()).count()
        if active >= CLIENT_PLANS[me.active_plan][3]:
            messages.error(r, "You have reached your plan's active project limit.")
            return redirect("plans")
        p = f.save(commit=False)
        p.client, p.live, p.expires = me, not free, today() + timedelta(days=30)
        p.featured = me.active_plan in ("business", "enterprise")
        p.save()
        return pay(r, "project", p.pk, 10) if free else redirect("projects")
    return form_page(r, "Post a project", f, "Post project", "Client Free pays $10 per 30-day post.")

@need("client")
def get_matched(r):
    f = MatchForm(r.POST or None)
    if f.is_valid():
        d = f.cleaned_data
        summary = d.pop("summary")
        found = match(r.profile, **d)
        for c in found: make_lead(r.profile, c, summary, free=True)
        messages.success(r, f"Your request went to {len(found)} consultants: {', '.join(map(str, found)) or 'none matched, try a broader skill'}.")
        return redirect("dashboard")
    return form_page(r, "Get matched", f, "Send request")

@need("client")
@require_POST
def book(r, pk):
    s = get(Slot, pk=pk, booking=None, start__gt=timezone.now())
    return pay(r, "booking", pk, s.consultant.fee_30 if s.minutes == 30 else s.consultant.fee_60)

@need("consultant")
def add_slot(r):
    f = SlotForm(r.POST or None)
    if f.is_valid():
        s = f.save(commit=False)
        s.consultant = r.profile
        s.save()
        return redirect("add_slot")
    return form_page(r, "Add an available slot", f, "Add slot", f"Times are in {r.profile.timezone}.")

@need()
@require_POST
def progress(r, pk):
    b = get(Booking, pk=pk)
    if r.profile == b.consultant: b.consultant_done = True
    elif r.profile == b.client and b.consultant_done: b.client_confirmed = True
    else: raise Http404
    b.save()
    return redirect("dashboard")

@need("consultant")
@require_POST
def record(r, pk):
    l = get(Lead, pk=pk, consultant=r.profile)
    if l.free or l.unlocked or not r.profile.lead_price:
        Booking.objects.get_or_create(client=l.client, consultant=r.profile, title=(l.project.title if l.project else f"Lead #{l.pk}"))
    return redirect("dashboard")

@need("client")
def review(r, pk):
    b = get(Booking, pk=pk, client=r.profile, client_confirmed=True, review=None)
    f = ReviewForm(r.POST or None, instance=Review(booking=b))
    if f.is_valid():
        f.save()
        return redirect("detail", b.consultant.pk)
    return form_page(r, f"Review {b.consultant}", f, "Post review")

@need()
def chat(r, pk):
    me, other = r.profile, get(Profile, pk=pk)
    if not can_chat(me, other):
        messages.error(r, "Direct chat needs a Premium or Exclusive consultant and a paid client plan.")
        return redirect("plans")
    if r.method == "POST" and r.POST.get("text", "").strip():
        Message.objects.create(sender=me, recipient=other, text=r.POST["text"][:2000])
        email(other, "New message", f"{me} sent you a message.")
        return redirect("chat", pk)
    thread = Message.objects.filter(Q(sender=me, recipient=other) | Q(sender=other, recipient=me)).order_by("created")
    return render(r, "chat.html", {"other": other, "thread": thread})

@need("client")
def assistant(r):
    history = r.session.get("chat", [])
    if r.method == "POST":
        if "confirm" in r.POST:
            p = r.session.pop("proposal", None)
            if p:
                c = get(consultants(), pk=p["consultant_id"])
                make_lead(r.profile, c, p["summary"], free=True)
                messages.success(r, f"Sent to {c}.")
        elif r.POST.get("text", "").strip():
            history = history[-12:] + [{"role": "user", "content": r.POST["text"][:2000]}]
            try:
                from .bot import reply
                r.session["chat"] = history + [{"role": "assistant", "content": reply(r, history)}]
            except Exception:
                import logging
                logging.exception("chatbot")
                messages.error(r, "The assistant is unavailable. Use Get matched instead.")
        return redirect("assistant")
    p = r.session.get("proposal")
    return render(r, "assistant.html", {"history": history, "p": p, "pc": p and consultants().filter(pk=p["consultant_id"]).first()})

def articles(r): return render(r, "articles.html", {"articles": Article.objects.order_by("-pk")})

def contact(r):
    f = ContactForm(r.POST or None)
    if f.is_valid():
        d = f.cleaned_data
        send_mail(f"Contact from {d['name']}", f"{d['message']}\n\n{d['email']}", None, [settings.DEFAULT_FROM_EMAIL])
        messages.success(r, "Message sent.")
        return redirect("contact")
    return form_page(r, "Contact us", f, "Send message")
