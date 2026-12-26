from django.urls import path
from . import views as v
def p(route, view): return path(route, view, name=view.__name__)
urlpatterns = [p("", v.home), p("consultants/", v.listing), p("consultants/<int:pk>/", v.detail), p("signup/", v.signup),
    p("profile/", v.edit), p("dashboard/", v.dashboard), p("plans/", v.plans), p("buy/<slug:slug>/<slug:cycle>/", v.buy),
    p("feature/", v.feature), p("paid/<int:pk>/", v.paid), p("lead/<int:pk>/unlock/", v.unlock), p("lead/<int:pk>/record/", v.record),
    p("projects/", v.projects), p("projects/new/", v.post_project), p("projects/<int:pk>/interest/", v.interest),
    p("match/", v.get_matched), p("book/<int:pk>/", v.book), p("slots/", v.add_slot), p("booking/<int:pk>/", v.progress),
    p("review/<int:pk>/", v.review), p("chat/<int:pk>/", v.chat), p("assistant/", v.assistant), p("articles/", v.articles), p("contact/", v.contact)]
