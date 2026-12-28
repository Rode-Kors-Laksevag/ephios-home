from datetime import date, timedelta

from django.contrib.auth.models import Group
from django.contrib.staticfiles import finders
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

from .conftest import enabled_plugins, readiness_level


class PluginRegistrationTests(TestCase):
    def test_plugin_is_visible_and_toggleable_in_general_settings(self):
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

    def test_readiness_level_can_be_changed_in_general_settings(self):
        staff = UserProfile.objects.create(
            email="admin@example.test", display_name="Admin", is_staff=True
        )
        self.client.force_login(staff)
        preferences = global_preferences_registry.manager()
        self.assertEqual(preferences["general__readiness_level"], "white")

        response = self.client.post(
            reverse("core:settings_instance"),
            {
                "general__organization_name": preferences["general__organization_name"],
                "general__enabled_plugins": list(preferences["general__enabled_plugins"]),
                "general__readiness_level": "orange",
            },
        )
        self.assertRedirects(response, reverse("core:settings_instance"))
        self.assertEqual(
            global_preferences_registry.manager()["general__readiness_level"],
            "orange",
        )


class HeadStylesheetTests(TestCase):
    def setUp(self):
        self.user = UserProfile.objects.create(email="member@example.test", display_name="Member")
        self.client.force_login(self.user)

    def test_readiness_stylesheet_is_discoverable_and_injected_via_html_head(self):
        self.assertIsNotNone(finders.find("home/readiness.css"))

        for url_name in ("core:home", "home:home"):
            with self.subTest(url_name=url_name):
                response = self.client.get(reverse(url_name))
                self.assertEqual(response.status_code, 200)
                self.assertContains(
                    response, '<link rel="stylesheet" href="/static/home/readiness.css">'
                )
                self.assertNotContains(response, ".alert-orange")
                self.assertNotContains(response, ".text-bg-orange")

    def test_disabled_plugin_does_not_inject_head_stylesheet(self):
        with enabled_plugins(
            "ephios.plugins.baseshiftstructures",
            "ephios.plugins.basesignupflows",
            "ephios.plugins.pages",
        ):
            response = self.client.get(reverse("core:home"))
            self.assertEqual(response.status_code, 200)
            self.assertNotContains(response, "home/readiness.css")


class StockHomepageIntegrationTests(TestCase):
    def setUp(self):
        self.user = UserProfile.objects.create(email="member@example.test", display_name="Member")
        self.client.force_login(self.user)

    def test_navbar_links_to_home_dashboard_without_non_stock_keys(self):
        stock_response = self.client.get(reverse("core:home"))
        self.assertEqual(stock_response.status_code, 200)
        self.assertContains(stock_response, f'href="{reverse("home:home")}"')
        self.assertContains(stock_response, "Dashboard")

        nav_on_stock = [
            item for item in stock_response.context["nav"] if item["url"] == reverse("home:home")
        ]
        self.assertEqual(len(nav_on_stock), 1)
        self.assertFalse(nav_on_stock[0]["active"])
        self.assertNotIn("sort", nav_on_stock[0])

        dashboard_response = self.client.get(reverse("home:home"))
        nav_on_home = [
            item
            for item in dashboard_response.context["nav"]
            if item["url"] == reverse("home:home")
        ]
        self.assertEqual(len(nav_on_home), 1)
        self.assertTrue(nav_on_home[0]["active"])
        self.assertNotIn("sort", nav_on_home[0])

    def test_stock_homepage_renders_readiness_upcoming_events_and_shortcuts(self):
        # Default white readiness: shows upcoming events card and shortcuts, no readiness alert.
        response = self.client.get(reverse("core:home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Upcoming events")
        self.assertContains(response, "Quick shortcuts")
        self.assertContains(response, "Open dashboard")
        self.assertContains(response, f'href="{reverse("home:home")}"')
        self.assertContains(response, f'href="{reverse("core:event_list")}"')
        self.assertContains(response, f'href="{reverse("core:workinghours_own")}"')
        for level in READINESS_LEVELS.values():
            self.assertNotContains(response, str(level["title"]))

        # Active readiness levels render banner + badge + meaning on both stock / and /home/.
        for key, meta in READINESS_LEVELS.items():
            with self.subTest(readiness=key), readiness_level(key):
                for url_name in ("core:home", "home:home"):
                    page = self.client.get(reverse(url_name))
                    self.assertContains(page, str(meta["title"]))
                    self.assertContains(page, str(meta["meaning"]))
                    self.assertContains(page, f'alert-{meta["color"]}')
                    self.assertContains(page, f'text-bg-{meta["color"]}')

    def test_shortcuts_respect_user_permissions_and_enabled_plugins(self):
        # Plain member sees basic shortcuts only.
        response = self.client.get(reverse("core:home"))
        self.assertContains(response, f'href="{reverse("core:event_list")}"')
        self.assertNotContains(response, f'href="{reverse("core:userprofile_list")}"')
        self.assertNotContains(response, f'href="{reverse("core:group_list")}"')
        self.assertNotContains(response, f'href="{reverse("files:document_list")}"')
        self.assertNotContains(response, f'href="{reverse("core:settings_instance")}"')

        # Grant permissions -> corresponding shortcuts appear.
        assign_perm("core.view_userprofile", self.user)
        assign_perm("auth.view_group", self.user)
        assign_perm("files.add_document", self.user)
        self.user.is_staff = True
        self.user.save()

        with enabled_plugins(
            "ephios.plugins.baseshiftstructures",
            "ephios.plugins.basesignupflows",
            "ephios.plugins.files",
            "ephios.plugins.pages",
            "ephios_home",
        ):
            response = self.client.get(reverse("core:home"))
            self.assertContains(response, f'href="{reverse("core:userprofile_list")}"')
            self.assertContains(response, f'href="{reverse("core:group_list")}"')
            self.assertContains(response, f'href="{reverse("files:document_list")}"')
            self.assertContains(response, f'href="{reverse("core:settings_instance")}"')

        # Disabling files plugin hides Files shortcut even when user has files.add_document.
        with enabled_plugins(
            "ephios.plugins.baseshiftstructures",
            "ephios.plugins.basesignupflows",
            "ephios.plugins.pages",
            "ephios_home",
        ):
            response = self.client.get(reverse("core:home"))
            self.assertNotContains(response, f'href="{reverse("files:document_list")}"')

    def test_changelog_only_shown_when_pages_enabled_and_page_exists(self):
        # No changelog page yet -> must not render a 404 link on / or /home/.
        for url_name in ("core:home", "home:home"):
            response = self.client.get(reverse(url_name))
            self.assertNotContains(response, "Changelog")
            self.assertNotContains(response, "/page/changelog/")

        # Create changelog page -> link appears on both / and /home/ and resolves cleanly.
        Page.objects.create(title="Changelog", slug="changelog", content="Release notes")
        for url_name in ("core:home", "home:home"):
            response = self.client.get(reverse(url_name))
            self.assertContains(response, "Changelog")
            self.assertContains(response, "/page/changelog/")
        self.assertEqual(self.client.get("/page/changelog/").status_code, 200)

        # Disable pages plugin -> changelog link disappears again on both / and /home/.
        with enabled_plugins(
            "ephios.plugins.baseshiftstructures",
            "ephios.plugins.basesignupflows",
            "ephios_home",
        ):
            for url_name in ("core:home", "home:home"):
                response = self.client.get(reverse(url_name))
                self.assertNotContains(response, "Changelog")
                self.assertNotContains(response, "/page/changelog/")

    def test_shortcuts_include_external_plugin_nav_links_without_userprofile_entries(self):
        from ephios.core.context import NAV_USERPROFILE_KEY
        from ephios.core.signals import nav_link

        def external_nav(sender, request, **kwargs):
            return [
                {"label": "Vehicles", "url": "/vehicles/", "active": False},
                {
                    "label": "My profile tool",
                    "url": "/profile-tool/",
                    "group": NAV_USERPROFILE_KEY,
                    "active": False,
                },
            ]

        external_nav.__module__ = "ephios_home.test_external_nav"
        nav_link.connect(external_nav, dispatch_uid="test.external_nav_shortcut")
        try:
            # Pretend receiver belongs to a third-party plugin by calling get_shortcuts directly
            # with a patched module name that starts outside ephios_home/ephios.core/ephios.plugins.
            from unittest.mock import patch

            external_nav.__module__ = "ephios_thirdparty.signals"
            with patch(
                "ephios.core.plugins.is_receiver_path_enabled",
                side_effect=lambda mod: mod.startswith(("ephios.", "ephios_home", "ephios_thirdparty")),
            ):
                response = self.client.get(reverse("home:home"))
            shortcut_urls = [s["url"] for s in response.context["shortcuts"]]
            self.assertIn("/vehicles/", shortcut_urls)
            self.assertNotIn("/profile-tool/", shortcut_urls)
            self.assertContains(response, "fa-car")
        finally:
            nav_link.disconnect(dispatch_uid="test.external_nav_shortcut")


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
        self.assertContains(response, "Quick shortcuts")

    def test_anonymous_redirects_to_login(self):
        self.client.logout()
        response = self.client.get(reverse("home:home"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response["Location"])

    def test_disabled_plugin_redirects_home_and_hides_stock_hooks(self):
        with (
            enabled_plugins(
                "ephios.plugins.baseshiftstructures",
                "ephios.plugins.basesignupflows",
                "ephios.plugins.pages",
            ),
            readiness_level("red"),
        ):
            response = self.client.get(reverse("home:home"))
            self.assertRedirects(response, reverse("core:home"))

            stock_home = self.client.get(reverse("core:home"))
            self.assertEqual(stock_home.status_code, 200)
            self.assertNotContains(stock_home, reverse("home:home"))
            self.assertNotContains(stock_home, "Open dashboard")
            self.assertNotContains(stock_home, "Quick shortcuts")
            self.assertNotContains(stock_home, "Red readiness")
            self.assertNotContains(stock_home, "home/readiness.css")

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
        for url_name in ("core:home", "home:home"):
            with self.subTest(url_name=url_name):
                response = self.client.get(reverse(url_name))
                self.assertContains(response, "Upcoming events")
                self.assertContains(response, "No upcoming events")
                self.assertNotContains(response, 'aria-label="Pagination"')

    def test_an_upcoming_event_shows_its_title_and_location_on_stock_home_and_dashboard(self):
        event, _ = self.make_event("Rescue drill", starts_in=timedelta(days=1))
        assign_perm("core.view_event", self.user, event)
        for url_name in ("core:home", "home:home"):
            with self.subTest(url_name=url_name):
                response = self.client.get(reverse(url_name))
                self.assertContains(response, "Rescue drill")
                self.assertContains(response, "Base Depot")

    def test_events_the_user_may_not_see_are_hidden(self):
        self.make_event("Secret briefing", starts_in=timedelta(days=1))
        self.assertNotContains(self.client.get(reverse("core:home")), "Secret briefing")
        self.assertNotContains(self.client.get(reverse("home:home")), "Secret briefing")

    def test_a_global_grant_shows_every_event(self):
        self.make_event("Open to all", starts_in=timedelta(days=1))
        assign_perm("core.view_event", self.user)
        self.assertContains(self.client.get(reverse("core:home")), "Open to all")
        self.assertContains(self.client.get(reverse("home:home")), "Open to all")

    def test_group_membership_decides_event_visibility(self):
        """An event granted to a group is invisible until you are in that group."""
        event, _ = self.make_event("Group only", starts_in=timedelta(days=1))
        group = Group.objects.create(name="Rescue team")
        assign_perm("core.view_event", group, event)
        self.assertNotContains(self.client.get(reverse("core:home")), "Group only")
        self.assertNotContains(self.client.get(reverse("home:home")), "Group only")
        self.user.groups.add(group)
        self.assertContains(self.client.get(reverse("core:home")), "Group only")
        self.assertContains(self.client.get(reverse("home:home")), "Group only")

    def test_requested_participations_are_not_offered_for_disposition_on_dashboard(self):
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
        self.assertNotContains(self.client.get(reverse("core:home")), "Yesterday drill")
        self.assertNotContains(self.client.get(reverse("home:home")), "Yesterday drill")

    def test_only_the_soonest_events_are_listed_in_order(self):
        for number in range(5):
            event, _ = self.make_event(f"Drill {number}", starts_in=timedelta(days=5 - number))
            assign_perm("core.view_event", self.user, event)
        for url_name in ("core:home", "home:home"):
            with self.subTest(url_name=url_name):
                body = self.client.get(reverse(url_name)).content.decode()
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

    def test_unrelated_query_parameters_do_not_filter_upcoming_events(self):
        event, _ = self.make_event("Rescue drill", starts_in=timedelta(days=1))
        assign_perm("core.view_event", self.user, event)
        response = self.client.get(f'{reverse("core:home")}?query=unrelated&direction=until')
        self.assertContains(response, "Rescue drill")
