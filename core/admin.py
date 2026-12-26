from django.contrib import admin
from .models import *

@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ["__str__", "role", "plan", "completed_projects", "paid_until", "company_verified"]
    list_filter = ["role", "plan"]

@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ["__str__", "consultant_done", "client_confirmed", "admin_approved"]
    readonly_fields = ["admin_approved"]
    actions = ["approve"]
    @admin.action(description="Approve completion")
    def approve(self, request, qs):
        for b in qs.filter(consultant_done=True, client_confirmed=True, admin_approved=False):
            b.admin_approved = True
            b.save()
            b.consultant.completed_projects += 1
            b.consultant.save()

for model in (Category, Project, Lead, Slot, Review, Message, Payment, Article, Banner):
    admin.site.register(model)
