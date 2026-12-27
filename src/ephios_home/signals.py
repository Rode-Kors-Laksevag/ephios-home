from django.dispatch import receiver
from django.template.loader import render_to_string
from django.templatetags.static import static
from django.urls import reverse
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _

from ephios.core.signals import HTML_HEAD, HTML_HOMEPAGE_INFO, insert_html, nav_link

from ephios_home.dynamic_preferences_registry import get_current_readiness
from ephios_home.views import get_shortcuts, get_upcoming_events


@receiver(nav_link, dispatch_uid="ephios_home.signals.nav_link")
def add_nav_link(sender, request, **kwargs):
    if not request.user.is_authenticated:
        return []
    return [
        {
            "label": _("Dashboard"),
            "url": reverse("home:home"),
            "active": bool(
                request.resolver_match and request.resolver_match.app_name == "home"
            ),
        }
    ]


@receiver(
    insert_html,
    sender=HTML_HEAD,
    dispatch_uid="ephios_home.signals.head",
)
def render_head(sender, request, **kwargs):
    return format_html(
        '<link rel="stylesheet" href="{}">',
        static("home/readiness.css"),
    )


@receiver(
    insert_html,
    sender=HTML_HOMEPAGE_INFO,
    dispatch_uid="ephios_home.signals.homepage_info",
)
def render_homepage_info(sender, request, **kwargs):
    if not request.user.is_authenticated:
        return ""
    if request.resolver_match and request.resolver_match.view_name == "home:home":
        return ""
    return render_to_string(
        "home/homepage_info.html",
        {
            "readiness": get_current_readiness(),
            "upcoming_events": get_upcoming_events(request),
            "shortcuts": get_shortcuts(request),
            "dashboard_url": reverse("home:home"),
        },
        request=request,
    )
