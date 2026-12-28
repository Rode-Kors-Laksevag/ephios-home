# ephios-home

A standalone Dashboard plugin for [ephios](https://github.com/ephios-dev/ephios), built exclusively with stock `ephios >= 0.27` APIs.

## Features

- **Dedicated Dashboard (`/dashboard/`)**:
  - Linked from the main navbar as **Dashboard** (`nav_link`) without overriding stock ephios's `/` start page.
  - Displays the active **Readiness level** alert banner (`white`, `green`, `yellow`, `orange`, `red`), `HTML_HOMEPAGE_INFO` widgets from other enabled plugins (such as Important news from `ephios-content`) side-by-side with the **Upcoming events** card (next 4 events visible to the current user), pending requests / consequence confirmation widgets, and a clean **More** card linking enabled external plugins (plus `Changelog` when `ephios.plugins.pages` is enabled and a `changelog` page exists).
  - Automatically hidden and redirected to `/` when disabled under **Settings -> General -> Enabled plugins**.
- **Clean Stock `/` Integration (`HTML_HOMEPAGE_INFO` + `HTML_HEAD`)**:
  - Injects only the active **Readiness level** banner on stock `/` when readiness is elevated (leaving stock `/` uncluttered), plus the light/dark readiness stylesheet (`static/home/readiness.css`) via `HTML_HEAD`.

## Installation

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

## License

MIT
