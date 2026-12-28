from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.safestring import mark_safe
from django.utils.translation import gettext_lazy as _
from django.views.generic import TemplateView

from ephios.core.context import NAV_USERPROFILE_KEY
from ephios.core.plugins import get_enabled_plugins
from ephios.core.signals import HTML_HOMEPAGE_INFO, insert_html, nav_link
from ephios.core.views.event import EventFilterForm, EventListView

from ephios_home.dynamic_preferences_registry import get_current_readiness

UPCOMING_EVENT_COUNT = 4
PLUGIN_SHORTCUT_ICONS = (
    ("/vehicles/", "fa-car"),
    ("/map/", "fa-map-marked-alt"),
    ("/depot/", "fa-warehouse"),
    ("/equipment/", "fa-toolbox"),
    ("/packing-lists/", "fa-clipboard-list"),
    ("/deviations/", "fa-exclamation-triangle"),
    ("/news/", "fa-newspaper"),
    ("/procedures/", "fa-book"),
    ("/content/documents/", "fa-folder-open"),
    ("/files/", "fa-file-alt"),
    ("/forms/", "fa-wpforms"),
)


def get_upcoming_events(request, limit=UPCOMING_EVENT_COUNT):
    """Return the next upcoming events visible to ``request.user``."""
    event_list_view = EventListView(request=request)
    event_list_view.filter_form = EventFilterForm(data=None, request=request)
    return event_list_view.get_queryset()[:limit]


def get_shortcuts(request):
    """Build quick shortcut links from stock enabled plugins and user permissions."""
    enabled = {plugin.module for plugin in get_enabled_plugins()}
    user = request.user
    shortcuts = [
        {
            "label": _("Events"),
            "icon": "fa-calendar-alt",
            "url": reverse("core:event_list"),
        },
        {
            "label": _("Working hours"),
            "icon": "fa-clock",
            "url": reverse("core:workinghours_own"),
        },
    ]
    if user.has_perm("core.view_userprofile"):
        shortcuts.append(
            {
                "label": _("Users"),
                "icon": "fa-users",
                "url": reverse("core:userprofile_list"),
            }
        )
    if user.has_perm("auth.view_group"):
        shortcuts.append(
            {
                "label": _("Groups"),
                "icon": "fa-user-friends",
                "url": reverse("core:group_list"),
            }
        )
    if "ephios.plugins.files" in enabled and user.has_perm("files.add_document"):
        shortcuts.append(
            {
                "label": _("Files"),
                "icon": "fa-file-alt",
                "url": reverse("files:document_list"),
            }
        )
    if "ephios.plugins.pages" in enabled:
        from ephios.plugins.pages.models import Page

        if Page.objects.filter(slug="changelog").exists():
            shortcuts.append(
                {
                    "label": _("Changelog"),
                    "icon": "fa-clipboard-list",
                    "url": reverse("pages:page_detail", kwargs={"slug": "changelog"}),
                }
            )
    seen_urls = {str(item["url"]) for item in shortcuts}
    for receiver, items in nav_link.send(None, request=request):
        if receiver.__module__.startswith(("ephios.core.", "ephios.plugins.", "ephios_home.")):
            continue
        for item in items:
            if item.get("group") == NAV_USERPROFILE_KEY:
                continue
            url = str(item.get("url") or "")
            if not url or url in seen_urls:
                continue
            seen_urls.add(url)
            icon = next(
                (fa for prefix, fa in PLUGIN_SHORTCUT_ICONS if url.startswith(prefix)),
                "fa-puzzle-piece",
            )
            shortcuts.append({"label": item["label"], "icon": icon, "url": url})
    if user.is_staff:
        shortcuts.append(
            {
                "label": _("Settings"),
                "icon": "fa-cogs",
                "url": reverse("core:settings_instance"),
            }
        )
    return shortcuts


class HomeView(LoginRequiredMixin, TemplateView):
    template_name = "home/home.html"

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if not any(plugin.module == "ephios_home" for plugin in get_enabled_plugins()):
            return redirect("core:home")
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["upcoming_events"] = get_upcoming_events(self.request)
        context["shortcuts"] = get_shortcuts(self.request)
        context["readiness"] = get_current_readiness()
        homepage_fragments = [
            html
            for receiver, html in insert_html.send(
                sender=HTML_HOMEPAGE_INFO, request=self.request
            )
            if receiver.__module__ != "ephios_home.signals" and html and html.strip()
        ]
        context["homepage_info"] = mark_safe("\n".join(homepage_fragments))
        return context
