from django.dispatch import receiver
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from ephios.core import signals as core_signals
from ephios.core.signals import HTML_HOMEPAGE_INFO, insert_html, nav_link

from ephios_home._compat import buttons_for, get_default_more_menu, page_buttons
from ephios_home.dynamic_preferences_registry import get_current_readiness
from ephios_home.views import HomeView

__all__ = [
    "HOME",
    "add_nav_link",
    "buttons_for",
    "page_buttons",
    "provide_home_view",
    "render_homepage_info",
]

HOME = HomeView.as_view()


def provide_home_view(sender, request, **kwargs):
    return HOME


if (home_view_signal := getattr(core_signals, "home_view", None)) is not None:
    home_view_signal.connect(
        provide_home_view,
        dispatch_uid="ephios_home.signals.home_view",
    )


@receiver(nav_link, dispatch_uid="ephios_home.signals.nav_link")
def add_nav_link(sender, request, **kwargs):
    if not request.user.is_authenticated:
        return []
    if getattr(core_signals, "home_view", None) is not None:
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
    sender=HTML_HOMEPAGE_INFO,
    dispatch_uid="ephios_home.signals.homepage_info",
)
def render_homepage_info(sender, request, **kwargs):
    if not request.user.is_authenticated:
        return ""
    if getattr(request, "_ephios_home_view", False) or (
        request.resolver_match and request.resolver_match.view_name == "home:home"
    ):
        return ""
    return render_to_string(
        "home/homepage_info.html",
        {
            "readiness": get_current_readiness(),
            "action_buttons": buttons_for(request, "home"),
            "more_menu": buttons_for(request, "home_more", get_default_more_menu()),
            "dashboard_url": reverse("home:home"),
        },
        request=request,
    )
