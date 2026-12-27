from django.db import DatabaseError
from django.urls import NoReverseMatch, reverse
from django.utils.translation import gettext_lazy as _

from ephios.core import signals as core_signals
from ephios.core.plugins import PluginSignal, get_enabled_plugins

page_buttons = PluginSignal()
"""
Signal sent out to collect the action buttons plugins put on a page. Receivers receive
``request`` and ``page`` keyword arguments and should return a list of dicts with
``label`` and ``url``, and optionally ``icon``, ``critical``, ``sort``, ``plugin``
(module name that must be enabled), ``permission``, or ``any_permissions``.
"""


def is_plugin_enabled(module="ephios_home"):
    """Return True if the plugin module is currently enabled."""
    return any(plugin.module == module for plugin in get_enabled_plugins())


def buttons_for(request, page, own=()):
    """Return ``own`` and buttons plugins put on ``page``, in order, that this user may use."""
    local_offered = [
        button
        for __, buttons in page_buttons.send(sender=None, request=request, page=page)
        for button in buttons or ()
    ]
    core_buttons_for = getattr(core_signals, "buttons_for", None)
    if core_buttons_for is not None:
        return core_buttons_for(request, page, own=[*own, *local_offered])

    enabled = {plugin.module for plugin in get_enabled_plugins()}
    user = request.user
    return [
        button
        for button in sorted([*own, *local_offered], key=lambda button: button.get("sort", 0))
        if (not button.get("plugin") or button["plugin"] in enabled)
        and (not button.get("permission") or user.has_perm(button["permission"]))
        and (
            not button.get("any_permissions")
            or any(user.has_perm(permission) for permission in button["any_permissions"])
        )
    ]


def get_default_more_menu():
    """
    Return built-in ``home_more`` entries whose target plugins and pages exist.

    Only links to the ``changelog`` page when ``ephios.plugins.pages`` is enabled
    and a page with slug ``"changelog"`` exists, preventing dead 404 links on
    stock ephios instances.
    """
    if not is_plugin_enabled("ephios.plugins.pages"):
        return []
    try:
        from ephios.plugins.pages.models import Page

        if not Page.objects.filter(slug="changelog").exists():
            return []
        url = reverse("pages:page_detail", kwargs={"slug": "changelog"})
    except (ImportError, NoReverseMatch, DatabaseError):
        return []
    return [
        {
            "label": _("Changelog"),
            "icon": "fa-clipboard-list",
            "sort": 60,
            "url": url,
            "plugin": "ephios.plugins.pages",
        }
    ]
