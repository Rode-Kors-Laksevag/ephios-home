from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import redirect
from django.utils.safestring import mark_safe
from django.views.generic import TemplateView

from ephios.core.signals import HTML_HOMEPAGE_INFO, insert_html
from ephios.core.views.event import EventListView

from ephios_home._compat import buttons_for, get_default_more_menu, is_plugin_enabled
from ephios_home.dynamic_preferences_registry import get_current_readiness

UPCOMING_EVENT_COUNT = 4


class HomeView(LoginRequiredMixin, TemplateView):
    template_name = "home/home.html"

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if not is_plugin_enabled():
            return redirect("core:home")
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        self.request._ephios_home_view = True
        context = super().get_context_data(**kwargs)
        events = EventListView(request=self.request).get_queryset()
        context["upcoming_events"] = events[:UPCOMING_EVENT_COUNT]
        context["action_buttons"] = buttons_for(self.request, "home")
        context["more_menu"] = buttons_for(self.request, "home_more", get_default_more_menu())
        context["readiness"] = get_current_readiness()
        homepage_fragments = [
            html
            for __, html in insert_html.send(sender=HTML_HOMEPAGE_INFO, request=self.request)
            if html and html.strip()
        ]
        context["homepage_info"] = mark_safe("\n".join(homepage_fragments))
        return context
