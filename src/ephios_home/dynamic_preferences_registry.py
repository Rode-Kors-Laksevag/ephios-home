from django.utils.translation import gettext_lazy as _
from dynamic_preferences.registries import global_preferences_registry
from dynamic_preferences.types import ChoicePreference

from ephios.core.dynamic_preferences_registry import general_global_section

READINESS_LEVELS = {
    "green": {
        "color": "success",
        "title": _("Green readiness"),
        "meaning": _("Elevated readiness, review of the status of crew and equipment."),
    },
    "yellow": {
        "color": "warning",
        "title": _("Yellow readiness"),
        "meaning": _(
            "Reinforced readiness, alerting management, preparatory measures, testing of "
            "communications and other relevant equipment."
        ),
    },
    "orange": {
        "color": "orange",
        "title": _("Orange readiness"),
        "meaning": _(
            "Advance notice to crew and active preparatory measures, consider calling in some "
            "or all crew to deploy quickly."
        ),
    },
    "red": {
        "color": "danger",
        "title": _("Red readiness"),
        "meaning": _("Crew deployed on readiness duty."),
    },
}


@global_preferences_registry.register
class ReadinessLevelPreference(ChoicePreference):
    name = "readiness_level"
    verbose_name = _("Readiness level")
    section = general_global_section
    choices = [("white", _("White readiness"))] + [
        (key, level["title"]) for key, level in READINESS_LEVELS.items()
    ]
    default = "white"


def get_current_readiness():
    """Return the active readiness level metadata dict, or None for white readiness."""
    level = global_preferences_registry.manager()["general__readiness_level"]
    return READINESS_LEVELS.get(level)
