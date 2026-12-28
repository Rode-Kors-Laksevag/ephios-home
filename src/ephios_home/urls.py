from django.urls import path

from ephios_home.views import HomeView

app_name = "home"
urlpatterns = [
    path("dashboard/", HomeView.as_view(), name="dashboard"),
]
