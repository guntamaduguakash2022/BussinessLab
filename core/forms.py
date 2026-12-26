from zoneinfo import available_timezones
from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from .models import *
from .services import BRACKET_CHOICES

class Signup(UserCreationForm):
    first_name = forms.CharField()
    last_name = forms.CharField()
    email = forms.EmailField()
    role = forms.ChoiceField(choices=Profile._meta.get_field("role").choices)
    country = forms.CharField(initial="India")
    class Meta:
        model = User
        fields = ["username", "first_name", "last_name", "email"]

TZ = forms.Select(choices=[(z, z) for z in sorted(available_timezones())])
def profile_form(p):
    fields = "headline bio skills programming_languages categories spoken_languages country city timezone working_hours available hourly_rate fee_30 fee_60 github linkedin portfolio".split() \
        if p.is_consultant else "company spoken_languages country city timezone".split()
    return forms.modelform_factory(Profile, fields=fields, widgets={"timezone": TZ})

class ProjectForm(forms.ModelForm):
    class Meta:
        model = Project
        fields = ["title", "description", "budget"]

class SlotForm(forms.ModelForm):
    class Meta:
        model = Slot
        fields = ["start", "minutes"]
        widgets = {"start": forms.DateTimeInput(attrs={"type": "datetime-local"})}

class ReviewForm(forms.ModelForm):
    class Meta:
        model = Review
        fields = ["rating", "text"]

class MatchForm(forms.Form):
    skill = forms.CharField(help_text="Comma separated")
    budget = forms.ChoiceField(choices=BRACKET_CHOICES, required=False)
    language = forms.CharField(required=False)
    location = forms.CharField(required=False)
    available = forms.BooleanField(required=False)
    summary = forms.CharField(widget=forms.Textarea, label="What do you need?")

class ContactForm(forms.Form):
    name = forms.CharField()
    email = forms.EmailField()
    message = forms.CharField(widget=forms.Textarea)
