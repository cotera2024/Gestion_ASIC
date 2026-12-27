from django.urls import path

from hospital.decorators import group_protection
from hospital.views.panel import principal

urlpatterns = [
    path("panel/", group_protection(principal.admin_dashboard_view), name="admin-dashboard"),
    path("admin-dashboard/", group_protection(principal.admin_dashboard_view)),
]
