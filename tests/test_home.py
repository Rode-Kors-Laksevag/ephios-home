from datetime import date, timedelta

from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from dynamic_preferences.registries import global_preferences_registry
from guardian.shortcuts import assign_perm

from ephios.core.consequences import WorkingHoursConsequenceHandler
from ephios.core.dynamic_preferences_registry import EnabledPlugins
from ephios.core.models import (
    AbstractParticipation,
    Event,
    EventType,
    LocalParticipation,
    Shift,
    UserProfile,
)
from ephios.core.plugins import get_all_plugins
from ephios.core.signals import HTML_HOMEPAGE_INFO, insert_html
from ephios.plugins.pages.models import Page

from ephios_home.dynamic_preferences_registry import READINESS_LEVELS
from ephios_home.signals import HOME, buttons_for, page_buttons, provide_home_view

from .conftest import enabled_plugins, readiness_level


class PluginRegistrationTests(TestCase):
    def test_plugin_is_visible_and_toggleable_in_instance_settings(self):
        plugin = next(p for p in get_all_plugins() if p.module == "ephios_home")
        self.assertTrue(getattr(plugin, "visible", True))
        self.assertFalse(getattr(plugin, "force_enabled", False))
        self.assertEqual(plugin.app.label, "home")

        choices = dict(EnabledPlugins.get_choices())
        self.assertIn("ephios_home", choices)

        staff = UserProfile.objects.create(
            email="admin@example.test", display_name="Admin", is_staff=True
        )
        self.client.force_login(staff)
        response = self.client.get(reverse("core:settings_instance"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Home Page")
        self.assertContains(response, "Readiness level")

    def test_provide_home_view_returns_view_callable(self):
        self.assertIs(provide_home_view(sender=None, request=None), HOME)
        self.assertTrue(callable(HOME))


class HomeViewTests(TestCase):
    def setUp(self):
        self.user = UserProfile.objects.create(email="member@example.test", display_name="Member")
        self.client.force_login(self.user)

    def test_home_page_loads(self):
        response = self.client.get(reverse("home:home"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "home/home.html")
        self.assertNotContains(response, "Welcome to")
        self.assertNotContains(response, "Changelog")
        self.assertNotContains(response, "Open dashboard")

    def test_anonymous_redirects_to_login(self):
        self.client.logout()
        response = self.client.get(reverse("home:home"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response["Location"])

    def test_disabled_plugin_redirects_home_and_hides_stock_hooks(self):
        with enabled_plugins(
            "ephios.plugins.baseshiftstructures",
            "ephios.plugins.basesignupflows",
            "ephios.plugins.pages",
        ):
            response = self.client.get(reverse("home:home"))
            self.assertRedirects(response, reverse("core:home"))

            stock_home = self.client.get(reverse("core:home"))
            self.assertEqual(stock_home.status_code, 200)
            self.assertNotContains(stock_home, reverse("home:home"))
            self.assertNotContains(stock_home, "Open dashboard")

    def test_requests_and_results_are_shown_but_email_warnings_are_not(self):
        self.user.email_invalid = True
        self.user.save()
        WorkingHoursConsequenceHandler.create(
            user=self.user, when=date(2026, 1, 1), hours=2, reason="Rescue drill"
        )
        response = self.client.get(reverse("home:home"))
        self.assertContains(response, "Your requests")
        self.assertNotContains(response, "We failed to send notifications")

        group = Group.objects.create(name="Volunteers")
        self.user.groups.add(group)
        approver = UserProfile.objects.create(email="a@example.test", display_name="Approver")
        assign_perm("decide_workinghours_for_group", approver, group)
        self.client.force_login(approver)
        self.assertContains(self.client.get(reverse("home:home")), "Confirm results")

    def test_changelog_only_shown_when_pages_enabled_and_page_exists(self):
        # No changelog page yet -> must not render a 404 link.
        response = self.client.get(reverse("home:home"))
        self.assertNotContains(response, "Changelog")
        self.assertNotContains(response, "/page/changelog/")

        # Create changelog page -> link appears and resolves cleanly.
        Page.objects.create(title="Changelog", slug="changelog", content="Release notes")
        response = self.client.get(reverse("home:home"))
        self.assertContains(response, "Changelog")
        self.assertContains(response, "/page/changelog/")
        self.assertEqual(self.client.get("/page/changelog/").status_code, 200)

        # Disable pages plugin -> changelog link disappears again.
        with enabled_plugins(
            "ephios.plugins.baseshiftstructures",
            "ephios.plugins.basesignupflows",
            "ephios_home",
        ):
            response = self.client.get(reverse("home:home"))
            self.assertNotContains(response, "Changelog")
            self.assertNotContains(response, "/page/changelog/")

    def test_external_homepage_info_renders_on_dashboard_without_self_duplication(self):
        def extra_info(sender, request, **kwargs):
            return '<div class="card"><div class="card-body">External notice</div></div>'

        extra_info.__module__ = "ephios_home.test_receiver"
        insert_html.connect(
            extra_info,
            sender=HTML_HOMEPAGE_INFO,
            dispatch_uid="test.extra_homepage_info",
        )
        try:
            response = self.client.get(reverse("home:home"))
            self.assertContains(response, "External notice")
            self.assertContains(response, 'id="homepage-plugin-content"')
            self.assertNotContains(response, "Open dashboard")
        finally:
            insert_html.disconnect(
                sender=HTML_HOMEPAGE_INFO,
                dispatch_uid="test.extra_homepage_info",
            )


class StockHomepageAndNavTests(TestCase):
    def setUp(self):
        self.user = UserProfile.objects.create(email="member@example.test", display_name="Member")
        self.client.force_login(self.user)

    def test_navbar_links_to_home_dashboard(self):
        stock_response = self.client.get(reverse("core:home"))
        self.assertEqual(stock_response.status_code, 200)
        self.assertContains(stock_response, f'href="{reverse("home:home")}"')
        self.assertContains(stock_response, "Dashboard")

        dashboard_response = self.client.get(reverse("home:home"))
        nav_items = [item for item in dashboard_response.context["nav"] if item["url"] == reverse("home:home")]
        self.assertEqual(len(nav_items), 1)
        self.assertTrue(nav_items[0]["active"])

    def test_stock_start_page_shows_shortcut_panel_and_readiness_badge(self):
        # Default white readiness: panel shows shortcut to /home/, no readiness alert.
        response = self.client.get(reverse("core:home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Home dashboard")
        self.assertContains(response, "Open dashboard")
        self.assertContains(response, f'href="{reverse("home:home")}"')
        for level in READINESS_LEVELS.values():
            self.assertNotContains(response, str(level["title"]))

        # Active readiness levels render badge + meaning on both stock / and /home/.
        for key, meta in READINESS_LEVELS.items():
            with self.subTest(readiness=key), readiness_level(key):
                stock_response = self.client.get(reverse("core:home"))
                self.assertContains(stock_response, str(meta["title"]))
                self.assertContains(stock_response, str(meta["meaning"]))
                self.assertContains(stock_response, f'alert-{meta["color"]}')
                self.assertContains(stock_response, f'text-bg-{meta["color"]}')

                home_response = self.client.get(reverse("home:home"))
                self.assertContains(home_response, str(meta["title"]))
                self.assertContains(home_response, str(meta["meaning"]))
                self.assertContains(home_response, f'alert-{meta["color"]}')

    def test_readiness_preference_defaults_to_white(self):
        self.assertEqual(
            global_preferences_registry.manager()["general__readiness_level"],
            "white",
        )


class PageButtonsTests(TestCase):
    def setUp(self):
        self.user = UserProfile.objects.create(email="member@example.test", display_name="Member")
        self.client.force_login(self.user)

    def test_page_buttons_signal_filtering_sorting_and_rendering(self):
        def offer_buttons(sender, request, page, **kwargs):
            if page == "home":
                return [
                    {
                        "label": "Critical Dispatch",
                        "icon": "fa-bell",
                        "url": "/dispatch/",
                        "sort": 20,
                        "critical": True,
                        "permission": "core.add_event",
                    },
                    {
                        "label": "Quick Overview",
                        "icon": "fa-compass",
                        "url": "/overview/",
                        "sort": 10,
                    },
                    {
                        "label": "Any Perm Action",
                        "icon": "fa-wrench",
                        "url": "/any-perm/",
                        "sort": 30,
                        "any_permissions": ["core.add_event", "core.change_event"],
                    },
                    {
                        "label": "Missing Plugin Action",
                        "icon": "fa-ban",
                        "url": "/missing/",
                        "sort": 5,
                        "plugin": "nonexistent.plugin",
                    },
                ]
            if page == "home_more":
                return [
                    {
                        "label": "Manuals",
                        "icon": "fa-book",
                        "url": "/manuals/",
                        "sort": 15,
                    }
                ]
            return []

        offer_buttons.__module__ = "ephios_home.test_buttons"
        page_buttons.connect(offer_buttons, dispatch_uid="test.offer_buttons")
        try:
            # Without permissions: only unconstrained buttons appear.
            response = self.client.get(reverse("home:home"))
            self.assertContains(response, "Quick Overview")
            self.assertContains(response, "action-button", count=1)
            self.assertNotContains(response, "Critical Dispatch")
            self.assertNotContains(response, "Any Perm Action")
            self.assertNotContains(response, "Missing Plugin Action")
            self.assertContains(response, "Manuals")

            # Grant core.change_event -> Any Perm Action appears, Critical Dispatch still hidden.
            assign_perm("core.change_event", self.user)
            response = self.client.get(reverse("home:home"))
            self.assertContains(response, "Any Perm Action")
            self.assertNotContains(response, "Critical Dispatch")
            self.assertContains(response, "action-button", count=2)

            # Grant core.add_event -> Critical Dispatch appears in sort order with btn-danger.
            assign_perm("core.add_event", self.user)
            response = self.client.get(reverse("home:home"))
            body = response.content.decode()
            self.assertContains(response, "Critical Dispatch")
            self.assertContains(response, "btn-danger")
            self.assertContains(response, "action-button", count=3)
            self.assertLess(body.index("Quick Overview"), body.index("Critical Dispatch"))
            self.assertLess(body.index("Critical Dispatch"), body.index("Any Perm Action"))

            # Stock / also shows buttons in its shortcut panel.
            stock_response = self.client.get(reverse("core:home"))
            self.assertContains(stock_response, "Quick Overview")
            self.assertContains(stock_response, "Critical Dispatch")
            self.assertContains(stock_response, "Manuals")
        finally:
            page_buttons.disconnect(dispatch_uid="test.offer_buttons")

    def test_buttons_for_respects_own_entries_and_sort_order(self):
        request = self.client.get(reverse("home:home")).wsgi_request
        buttons = buttons_for(
            request,
            "custom_page",
            own=[
                {"label": "Second", "url": "/2/", "sort": 20},
                {"label": "First", "url": "/1/", "sort": 10},
            ],
        )
        self.assertEqual([b["label"] for b in buttons], ["First", "Second"])


class UpcomingEventsTests(TestCase):
    def setUp(self):
        self.user = UserProfile.objects.create(email="member@example.test", display_name="Member")
        self.client.force_login(self.user)
        self.type = EventType.objects.create(title="Exercise")

    def make_event(self, title, *, starts_in, location="Base Depot", label=""):
        event = Event.objects.create(title=title, location=location, type=self.type, active=True)
        start = timezone.now() + starts_in
        shift = Shift.objects.create(
            event=event,
            meeting_time=start,
            start_time=start,
            end_time=start + timedelta(hours=2),
            label=label,
            signup_flow_slug="instant_confirmation",
            structure_slug="uniform",
        )
        return event, shift

    def test_without_upcoming_events_the_card_stays_empty(self):
        response = self.client.get(reverse("home:home"))
        self.assertContains(response, "Upcoming events")
        self.assertContains(response, "No upcoming events")
        self.assertNotContains(response, "None yet")
        self.assertNotContains(response, "View events")
        self.assertNotContains(response, "aria-label=\"Pagination\"")

    def test_an_upcoming_event_shows_its_title_and_location(self):
        event, _ = self.make_event("Rescue drill", starts_in=timedelta(days=1))
        assign_perm("core.view_event", self.user, event)
        response = self.client.get(reverse("home:home"))
        self.assertContains(response, "Rescue drill")
        self.assertContains(response, "Base Depot")

    def test_events_the_user_may_not_see_are_hidden(self):
        self.make_event("Secret briefing", starts_in=timedelta(days=1))
        self.assertNotContains(self.client.get(reverse("home:home")), "Secret briefing")

    def test_a_global_grant_shows_every_event(self):
        self.make_event("Open to all", starts_in=timedelta(days=1))
        assign_perm("core.view_event", self.user)
        self.assertContains(self.client.get(reverse("home:home")), "Open to all")

    def test_group_membership_decides_event_visibility(self):
        """An event granted to a group is invisible until you are in that group."""
        event, _ = self.make_event("Group only", starts_in=timedelta(days=1))
        group = Group.objects.create(name="Rescue team")
        assign_perm("core.view_event", group, event)
        self.assertNotContains(self.client.get(reverse("home:home")), "Group only")
        self.user.groups.add(group)
        self.assertContains(self.client.get(reverse("home:home")), "Group only")

    def test_requested_participations_are_not_offered_for_disposition(self):
        event, shift = self.make_event("Night search", starts_in=timedelta(days=1))
        other = UserProfile.objects.create(email="maybe@example.test", display_name="Maybe Coming")
        LocalParticipation.objects.create(
            shift=shift, user=other, state=AbstractParticipation.States.REQUESTED
        )
        assign_perm("core.change_event", self.user, event)
        self.assertNotContains(
            self.client.get(reverse("home:home")), "Events with requested participations"
        )

    def test_past_events_are_not_listed(self):
        event, _ = self.make_event("Yesterday drill", starts_in=timedelta(days=-1))
        assign_perm("core.view_event", self.user, event)
        self.assertNotContains(self.client.get(reverse("home:home")), "Yesterday drill")

    def test_only_the_soonest_events_are_listed_in_order(self):
        for number in range(5):
            event, _ = self.make_event(f"Drill {number}", starts_in=timedelta(days=5 - number))
            assign_perm("core.view_event", self.user, event)
        body = self.client.get(reverse("home:home")).content.decode()
        self.assertNotIn("Drill 0", body)  # furthest away, past the cut-off
        for number in (1, 2, 3, 4):
            self.assertIn(f"Drill {number}", body)
        self.assertLess(body.index("Drill 4"), body.index("Drill 1"))

    def test_only_confirmed_participants_are_counted(self):
        event, shift = self.make_event("Night search", starts_in=timedelta(days=1))
        assign_perm("core.view_event", self.user, event)
        LocalParticipation.objects.create(
            shift=shift, user=self.user, state=AbstractParticipation.States.CONFIRMED
        )
        other = UserProfile.objects.create(email="maybe@example.test", display_name="Maybe Coming")
        LocalParticipation.objects.create(
            shift=shift, user=other, state=AbstractParticipation.States.REQUESTED
        )
        response = self.client.get(reverse("home:home"))
        stats = response.context["upcoming_events"][0].get_signup_stats()
        self.assertEqual(stats.confirmed_count, 1)
        self.assertNotContains(response, "Maybe Coming")
