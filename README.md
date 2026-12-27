# ephios-home

A standalone Home page plugin for [ephios](https://github.com/ephios-dev/ephios), built exclusively with stock `ephios >= 0.27` APIs.

## Features

- **Stock `/` Start Page Integration (`HTML_HOMEPAGE_INFO` + `HTML_HEAD`)**:
  - Configurable **Readiness level** alert banner (`white`, `green`, `yellow`, `orange`, `red`) managed under **Settings -> General** via `django-dynamic-preferences` (`general__readiness_level`).
  - Static readiness stylesheet (`static/home/readiness.css`) loaded via stock `insert_html` (`HTML_HEAD`) with full light/dark mode support.
  - **Upcoming events** card displaying the next 4 upcoming events visible to the current user (respecting object and group permissions, with signup statistics).
  - **Quick shortcuts** panel built from stock `get_enabled_plugins()` and `request.user.has_perm(...)` (Events, Working hours, and conditionally Users, Groups, Files, Settings, plus a Changelog link only when `ephios.plugins.pages` is enabled and a `changelog` page exists).
- **Standalone Home Dashboard (`/home/`)**:
  - Dedicated overview page (`home:home`) linked from the main navbar (`nav_link`) and from the quick shortcuts header on `/`.
  - Displays the readiness banner, upcoming events card, pending requests and consequence approval widgets, quick shortcuts, and `HTML_HOMEPAGE_INFO` fragments from other enabled plugins.
  - Automatically hidden and redirected to `/` when disabled under **Settings -> General -> Enabled plugins**.

## Installation

Install the package into your ephios environment:

```bash
pip install ephios-home
```

Ephios discovers the plugin automatically via the `ephios.plugins` entry point (`ephios_home = "ephios_home.apps.PluginApp"`). No changes to `INSTALLED_APPS`, `MIDDLEWARE`, or `urls.py` are required.

Enable **Home Page** under **Settings -> General -> Enabled plugins** in your ephios admin interface.

## Configuration

Under **Settings -> General**, administrators can set the **Readiness level** preference (`general__readiness_level`):

- **White readiness** (default): Normal operations (no banner shown).
- **Green readiness**: Elevated readiness, review of the status of crew and equipment.
- **Yellow readiness**: Reinforced readiness, alerting management, preparatory measures, testing of communications and other relevant equipment.
- **Orange readiness**: Advance notice to crew and active preparatory measures, consider calling in some or all crew to deploy quickly.
- **Red readiness**: Crew deployed on readiness duty.

## Compatibility

- Built and tested against pure stock `ephios==0.27.1`
- Python `>=3.11`

## License

MIT License. See [LICENSE](LICENSE).
