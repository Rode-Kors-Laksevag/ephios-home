# ephios-home

A standalone Home dashboard plugin for [ephios](https://github.com/ephios-dev/ephios), compatible with pure stock `ephios >= 0.27`.

## Features

- **Home Dashboard (`/home/`)**: Clean overview page with:
  - Configurable **Readiness level** banner (`white`, `green`, `yellow`, `orange`, `red`) managed under **Settings -> Instance**.
  - **Upcoming events** card displaying the next 4 upcoming events visible to the current user (respecting object and group permissions, with signup statistics).
  - **Pending requests** and **Confirm results** consequence widgets.
  - Extensible **Action buttons** (`page="home"`) and **More** shortcut tiles (`page="home_more"`), automatically linking to the `changelog` page when `ephios.plugins.pages` is enabled and a `changelog` page exists.
  - Renders `HTML_HOMEPAGE_INFO` content provided by other enabled plugins.
- **Stock ephios integration**:
  - Adds a **Dashboard** link in the main navigation bar (`nav_link`).
  - Displays the active readiness level badge and shortcut panel on stock ephios's `/` start page (`HTML_HOMEPAGE_INFO`).
  - Automatically hooks into `ephios.core.signals.home_view` when running on an ephios instance that provides that signal.
  - Can be enabled or disabled by administrators under **Settings -> Instance -> Enabled plugins**.

## Installation

Install the package into your ephios environment:

```bash
pip install ephios-home
```

Ephios discovers the plugin automatically via the `ephios.plugins` entry point (`ephios_home = "ephios_home.apps.PluginApp"`). No changes to `INSTALLED_APPS`, `MIDDLEWARE`, or `urls.py` are required.

Enable **Home Page** under **Settings -> Instance -> Enabled plugins** in your ephios admin interface.

## Configuration

Under **Settings -> Instance**, administrators can set the **Readiness level** preference (`general__readiness_level`):

- **White readiness** (default): Normal operations (no banner shown).
- **Green readiness**: Elevated readiness, review of the status of crew and equipment.
- **Yellow readiness**: Reinforced readiness, alerting management, preparatory measures, testing of communications and other relevant equipment.
- **Orange readiness**: Advance notice to crew and active preparatory measures, consider calling in some or all crew to deploy quickly.
- **Red readiness**: Crew deployed on readiness duty.

## Extending with Custom Buttons

Other plugins can inject primary action buttons (`page="home"`) or secondary shortcut tiles (`page="home_more"`) by connecting to `ephios_home.signals.page_buttons`:

```python
from django.dispatch import receiver
from django.urls import reverse_lazy
from django.utils.translation import gettext_lazy as _

from ephios_home.signals import page_buttons


@receiver(page_buttons, dispatch_uid="my_plugin.home_buttons")
def offer_home_buttons(sender, request, page, **kwargs):
    if page == "home":
        return [
            {
                "label": _("Quick Action"),
                "icon": "fa-bolt",
                "url": reverse_lazy("my_plugin:action"),
                "sort": 10,
                "critical": False,
                "permission": "my_plugin.use_action",
            }
        ]
    return []
```

Supported button dictionary keys: `label`, `url`, `icon` (Font Awesome class), `critical` (bool), `sort` (int), `plugin` (module path that must be enabled), `permission` (single permission string), and `any_permissions` (iterable of permission strings).

## Compatibility

- Tested against pure stock `ephios==0.27.1`
- Python `>=3.11`

## License

MIT License. See [LICENSE](LICENSE).
