from django.template.response import TemplateResponse as render


def admin_dashboard_view(request):
    return render(request, "pc/panel/panel_principal.html")
