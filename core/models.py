from datetime import timedelta
from django.db import models as m
from django.contrib.auth.models import User
from django.utils import timezone

# slug: (name, monthly, yearly, lead price, free-post limit)
CONSULTANT_PLANS = {"standard": ("Standard Member", 0, 0, 25), "verified": ("Verified Consultant", 29, 290, 5),
                    "premium": ("Premium Consultant", 59, 590, 5), "exclusive": ("Exclusive Partner", 149, 1490, 0)}
CLIENT_PLANS = {"free": ("Client Free", 0, 0, 1), "cverified": ("Client Verified", 9, 90, 3),
                "business": ("Client Business", 29, 290, 10), "enterprise": ("Client Enterprise", 79, 790, 10**6)}
RANK = {"standard": 1, "verified": 2, "premium": 3, "exclusive": 4}

def today(): return timezone.localdate()
def FK(to, **kw): return m.ForeignKey(to, m.CASCADE, **kw)

class Category(m.Model):
    name = m.CharField(max_length=80)
    parent = FK("self", null=True, blank=True, related_name="children")
    def __str__(self): return f"{self.parent} > {self.name}" if self.parent else self.name
    def tree(self):
        return [self.pk] + [i for c in self.children.all() for i in c.tree()]

class Profile(m.Model):
    user = m.OneToOneField(User, m.CASCADE)
    role = m.CharField(max_length=10, choices=[("consultant", "Consultant"), ("client", "Client")])
    headline = m.CharField(max_length=120, blank=True)
    bio = m.TextField(blank=True)
    skills = m.CharField(max_length=300, blank=True, help_text="Comma separated")
    programming_languages = m.CharField(max_length=200, blank=True)
    categories = m.ManyToManyField(Category, blank=True)
    spoken_languages = m.CharField(max_length=120, blank=True)
    country = m.CharField(max_length=60, default="India")
    city = m.CharField(max_length=60, blank=True)
    timezone = m.CharField(max_length=60, default="Asia/Kolkata")
    working_hours = m.CharField(max_length=100, blank=True)
    available = m.BooleanField("Available for new work", default=True)
    hourly_rate = m.PositiveIntegerField("Hourly rate (USD)", default=50)
    fee_30 = m.PositiveIntegerField("30-minute fee (USD)", default=25)
    fee_60 = m.PositiveIntegerField("60-minute fee (USD)", default=50)
    github = m.URLField(blank=True)
    linkedin = m.URLField(blank=True)
    portfolio = m.TextField("Past work and portfolio", blank=True)
    company = m.CharField(max_length=100, blank=True)
    company_verified = m.BooleanField(default=False)
    completed_projects = m.PositiveIntegerField(default=0)  # admin only
    plan = m.CharField(max_length=12, blank=True)
    paid_until = m.DateField(null=True, blank=True)
    featured_until = m.DateField(null=True, blank=True)

    def __str__(self): return self.user.get_full_name() or self.user.username
    @property
    def is_consultant(self): return self.role == "consultant"
    @property
    def plans(self): return CONSULTANT_PLANS if self.is_consultant else CLIENT_PLANS
    @property
    def active_plan(self):
        free = "standard" if self.is_consultant else "free"
        return self.plan if self.plan and self.paid_until and self.paid_until > today() else free
    @property
    def badge(self): return self.plans[self.active_plan][0]
    @property
    def eligible_tier(self):
        n = self.completed_projects
        return 4 if n >= 26 else 3 if n >= 6 else 2 if n >= 1 else 1
    @property
    def lead_price(self): return CONSULTANT_PLANS[self.active_plan][3]
    @property
    def rating(self):
        return Review.objects.filter(booking__consultant=self).aggregate(a=m.Avg("rating"))["a"]

def can_chat(a, b):
    pair = {a.role: a, b.role: b}
    return len(pair) == 2 and pair["consultant"].active_plan in ("premium", "exclusive") and pair["client"].active_plan != "free"

class Project(m.Model):
    client = FK(Profile)
    title = m.CharField(max_length=150)
    description = m.TextField()
    budget = m.CharField(max_length=60)
    live = m.BooleanField(default=False)
    featured = m.BooleanField(default=False)
    expires = m.DateField(null=True)
    def __str__(self): return self.title

class Lead(m.Model):
    client = FK(Profile, related_name="sent_leads")
    consultant = FK(Profile, related_name="leads")
    project = FK(Project, null=True, blank=True)
    summary = m.TextField()
    free = m.BooleanField(default=False)
    unlocked = m.BooleanField(default=False)
    created = m.DateTimeField(auto_now_add=True)

class Slot(m.Model):
    consultant = FK(Profile)
    start = m.DateTimeField()
    minutes = m.PositiveIntegerField(choices=[(30, "30 minutes"), (60, "60 minutes")])

class Booking(m.Model):
    client = FK(Profile, related_name="client_bookings")
    consultant = FK(Profile, related_name="consultant_bookings")
    slot = m.OneToOneField(Slot, m.SET_NULL, null=True, blank=True)
    title = m.CharField(max_length=150)
    consultant_done = m.BooleanField(default=False)
    client_confirmed = m.BooleanField(default=False)
    admin_approved = m.BooleanField(default=False)
    def __str__(self): return f"{self.title}: {self.client} / {self.consultant}"

class Review(m.Model):
    booking = m.OneToOneField(Booking, m.CASCADE)
    rating = m.PositiveIntegerField(choices=[(i, i) for i in range(1, 6)])
    text = m.TextField()

class Message(m.Model):
    sender = FK(Profile, related_name="sent")
    recipient = FK(Profile, related_name="received")
    text = m.TextField()
    created = m.DateTimeField(auto_now_add=True)

class Payment(m.Model):
    profile = FK(Profile)
    kind = m.CharField(max_length=10)
    ref = m.CharField(max_length=30)
    usd = m.PositiveIntegerField()
    gateway_id = m.CharField(max_length=200, blank=True)
    done = m.BooleanField(default=False)
    created = m.DateTimeField(auto_now_add=True)

class Article(m.Model):
    title = m.CharField(max_length=150)
    case_study = m.BooleanField(default=True)
    body = m.TextField()
    def __str__(self): return self.title

class Banner(m.Model):
    text = m.CharField(max_length=150)
    url = m.URLField()
    active = m.BooleanField(default=True)
    def __str__(self): return self.text
