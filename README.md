<img src="assets/icon.png" width="96" align="left" alt="TermoAlert">

# TermoAlert for Home Assistant

[![hacs][hacs-badge]][hacs] [![release][release-badge]][releases] [![license][license-badge]][license]

Bring Bucharest district-heating (CMTEB **TermoAlert**) outage status into Home
Assistant. Add your address, pick your heating point, and get per-location and
city-wide status, a live outage map, and outages you can follow — all without
keeping the mobile app installed.

<br clear="left">

<img src="docs/dashboard.png" alt="TermoAlert dashboard in Home Assistant" width="880">

> **Unofficial.** Not affiliated with or endorsed by CMTEB. Data belongs to CMTEB;
> use it responsibly (gentle polling, default 60 min).

---

## Features

- **Per-location status** — add one or more addresses; each becomes a device with
  a clear OK / deficit / shut-off state for **heating** and **hot water**.
- **City-wide status** — normal-operation %, buildings in deficit and shut off,
  with hot-water / heating / both breakdown.
- **Outage map** — every heating point, coloured by state, your own points
  highlighted, with a *issues-only / all* toggle.
- **Follow an outage** — tap the bell on any outage; get an event when it clears.
- **Two Lovelace cards** (status + map), theme-aware, no YAML required.
- **Configurable polling** (default 60 min) and multiple locations.
- Diagnostics, Romanian + English translations, HACS-ready.

---

## Installation

### Integration (HACS)

1. HACS → **⋮** → *Custom repositories* → add
   `https://github.com/oigan/termoalert-ha`, category **Integration**.
2. Install **TermoAlert (CMTEB)** and restart Home Assistant.
3. **Settings → Devices & Services → Add Integration → TermoAlert**.

<details><summary>Manual install</summary>

Copy `custom_components/termoalert/` into `config/custom_components/` and restart.
</details>

### Cards

Add the repository to HACS as a **Dashboard** too (or install manually):

1. Copy `termoalert-card/termoalert-card.js` and
   `termoalert-card/termoalert-map-card.js` into `config/www/`.
2. **Settings → Dashboards → ⋮ → Resources → Add Resource**, for each file:
   URL `/local/termoalert-card.js` (and `/local/termoalert-map-card.js`), type
   **JavaScript Module**.

---

### Integration icon

On Home Assistant 2026.3 and newer, the integration ships its own icon in
`custom_components/termoalert/brand/` (`icon.png` and `icon@2x.png`). No separate
Home Assistant brands pull request is needed. After an update first adds this
directory, restart Home Assistant Core so its cached integration metadata can
discover the brand assets.

## Configuration

1. **API key** — enter the CMTEB service API key (the API URL and header are
   pre-filled). It is validated immediately.
2. **Add a location** — type just the street name (no “Strada/Aleea”, e.g.
   `unir`); case and diacritics don’t matter.
3. **Pick the street**, then **pick your heating point** from the list. Done.

Add more locations or change the polling interval any time via **Configure** on
the integration.

---

## Entities

City-wide (one *București* device):

| Entity | Description |
|---|---|
| `sensor` **Funcționare normală** | % of buildings operating normally |
| `sensor` **Imobile deficitare** | % + `count`, `total`, `breakdown_*` |
| `sensor` **Imobile oprite** | % + `count`, `total`, `breakdown_*` |
| `sensor` **Avarii urmărite** | number of followed outages still active |

Per location (one device each):

| Entity | Description |
|---|---|
| `binary_sensor` **Avarie în zonă** | on when any outage is active; `avarii` attribute has details |
| `binary_sensor` **Încălzire afectată** | on when heating is affected |
| `binary_sensor` **Apă caldă afectată** | on when hot water is affected |
| `sensor` **Număr avarii** | count of active outages |
| `sensor` **Estimare remediere** | earliest estimated repair (or `N/A`) |

---

## Cards

### Status card

<img src="docs/card-preview.png" alt="TermoAlert status card" width="360">

Your locations first (with a top alert banner when *you* are affected), the
city-wide strip below. No config needed — it auto-detects the entities:

```yaml
type: custom:termoalert-card
# optional:
# system_position: bottom   # top | bottom | hidden
```

### Map card

<img src="docs/map-preview.png" alt="TermoAlert map card" width="360">

All heating points coloured by state; your own points are highlighted and the
map auto-zooms to them, with a **📍 La mine** recenter button:

```yaml
type: custom:termoalert-map-card
default_view: issues   # issues | all
height: 420
```

### Example dashboard

The three-column view above (status · map · a plain Entities card for quick
monitoring):

```yaml
type: horizontal-stack
cards:
  - type: custom:termoalert-card
  - type: custom:termoalert-map-card
  - type: entities
    title: Monitorizare
    entities:
      - binary_sensor.avarie_in_zona
      - binary_sensor.incalzire_afectata
      - binary_sensor.apa_calda_afectata
      - sensor.numar_avarii
      - sensor.estimare_remediere
      - sensor.avarii_urmarite
```

---

## Push notifications

Outages drive normal Home Assistant automations, so you can notify any way you
like (mobile app, Telegram, …). Ready-made blueprints:

- **New outage in your area** —
  [`blueprints/automation/termoalert_notify.yaml`](blueprints/automation/termoalert_notify.yaml)
  (triggers on the *Avarie în zonă* binary sensor).
- **Followed outage resolved** —
  [`blueprints/automation/termoalert_followed_resolved.yaml`](blueprints/automation/termoalert_followed_resolved.yaml)
  (triggers on the `termoalert_followed_resolved` event).

Import a blueprint, pick your `notify.*` service, and you’re set. Events on the
bus: `termoalert_new_avarie`, `termoalert_avarie_cleared`,
`termoalert_followed_resolved`. Services: `termoalert.follow_avarie` /
`termoalert.unfollow_avarie` (usable from automations too).

Example notification automation without a blueprint:

```yaml
automation:
  - alias: TermoAlert — avarie nouă
    trigger:
      - platform: state
        entity_id: binary_sensor.avarie_in_zona
        to: "on"
    action:
      - service: notify.mobile_app_telefonul_meu
        data:
          title: "⚠️ Avarie TermoAlert"
          message: >-
            {{ (state_attr('binary_sensor.avarie_in_zona','avarii') or [{}])[0].get('title','Avarie în zona ta') }}
```

---

## Troubleshooting

If a field looks empty, open **Settings → Devices & Services → TermoAlert → ⋮ →
Download diagnostics** — it includes the raw service responses (the API key is
redacted). See [docs/API.md](docs/API.md) for the endpoints used.

## License

[MIT](LICENSE).

[hacs]: https://github.com/hacs/integration
[hacs-badge]: https://img.shields.io/badge/HACS-Custom-41BDF5.svg?style=flat-square
[release-badge]: https://img.shields.io/github/v/release/oigan/termoalert-ha?style=flat-square
[releases]: https://github.com/oigan/termoalert-ha/releases
[license-badge]: https://img.shields.io/github/license/oigan/termoalert-ha?style=flat-square
[license]: LICENSE
