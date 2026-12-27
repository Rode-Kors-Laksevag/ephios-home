from django.utils.translation import gettext_lazy as _

from ephios.core.plugins import PluginConfig


class PluginApp(PluginConfig):
    name = "ephios_home"
    label = "home"

    class EphiosPluginMeta:
        name = _("Home Page")
        author = "Laksevåg Røde Kors"
        description = _(
            "This plugin adds a readiness level banner, upcoming events overview, "
            "quick shortcuts, and a Home dashboard."
        )

    def ready(self):
        from . import signals  # noqa: F401
