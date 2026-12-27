from contextlib import contextmanager

import pytest
from django.test import override_settings
from django.utils import translation
from dynamic_preferences.registries import global_preferences_registry

from ephios.core.plugins import get_all_plugins


@contextmanager
def enabled_plugins(*modules):
    preferences = global_preferences_registry.manager()
    before = list(preferences["general__enabled_plugins"])
    preferences["general__enabled_plugins"] = list(modules)
    try:
        yield
    finally:
        preferences["general__enabled_plugins"] = before


@contextmanager
def readiness_level(level):
    preferences = global_preferences_registry.manager()
    before = preferences["general__readiness_level"]
    preferences["general__readiness_level"] = level
    try:
        yield
    finally:
        preferences["general__readiness_level"] = before


@pytest.fixture(autouse=True)
def stock_test_settings():
    with (
        override_settings(
            COMPRESS_ENABLED=False,
            COMPRESS_PRECOMPILERS=(),
            LANGUAGE_CODE="en",
            PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"],
        ),
        translation.override("en"),
    ):
        yield


@pytest.fixture(autouse=True)
def enable_home_plugin(db):
    preferences = global_preferences_registry.manager()
    before_plugins = list(preferences["general__enabled_plugins"])
    before_readiness = preferences["general__readiness_level"]
    all_visible = [
        plugin.module for plugin in get_all_plugins() if getattr(plugin, "visible", True)
    ]
    if "ephios_home" not in all_visible:
        all_visible.append("ephios_home")
    preferences["general__enabled_plugins"] = all_visible
    preferences["general__readiness_level"] = "white"
    try:
        yield
    finally:
        preferences["general__enabled_plugins"] = before_plugins
        preferences["general__readiness_level"] = before_readiness
