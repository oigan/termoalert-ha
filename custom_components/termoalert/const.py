"""Constants for the TermoAlert integration."""

from __future__ import annotations

from datetime import timedelta
from typing import Final

DOMAIN: Final = "termoalert"

# Config / option keys
CONF_BASE_URL: Final = "base_url"
CONF_API_KEY: Final = "api_key"
CONF_API_KEY_HEADER: Final = "api_key_header"
CONF_SCAN_INTERVAL: Final = "scan_interval"
CONF_LOCATIONS: Final = "locations"

# Per-location keys
CONF_LOC_ID: Final = "id"
CONF_LOC_NAME: Final = "name"
CONF_LOC_STREET: Final = "street"
CONF_LOC_PT_ID: Final = "pt_id"
CONF_LOC_PT_NAME: Final = "pt_name"
CONF_LOC_SECTOR: Final = "sector"

# Defaults
DEFAULT_BASE_URL: Final = "https://avarii-api.cmteb.ro/api/"
DEFAULT_API_KEY_HEADER: Final = "apikey"
# The CMTEB service uses a single API key in the `apikey` header. It is not
# shipped in this public repo — enter it once in the config flow. You may set a
# default here locally for a one-click clone.
DEFAULT_API_KEY: Final = ""
DEFAULT_SCAN_INTERVAL_MINUTES: Final = 60
MIN_SCAN_INTERVAL_MINUTES: Final = 5
DEFAULT_SCAN_INTERVAL: Final = timedelta(minutes=DEFAULT_SCAN_INTERVAL_MINUTES)

# API paths (relative to base_url)
PATH_INDICATORI: Final = "indicatori/live"
PATH_AVARII_ALL: Final = "avarii/app/"
PATH_AVARII_SECTOR: Final = "avarii/app/sector/{sector}"
PATH_AVARII_PT: Final = "avarii/app/pt/{pt_id}"
PATH_AVARIE_BY_ID: Final = "avarii/app/{avarie_id}"
PATH_PT_LOCALIZATE: Final = "punctetermice/localizate"
PATH_PT_STRADA_LITE: Final = "punctetermice/strada/lite/{name}"
PATH_STRAZI_NUME: Final = "strazi/nume/{name}"

# Events fired on the HA bus
EVENT_NEW_AVARIE: Final = f"{DOMAIN}_new_avarie"
EVENT_AVARIE_CLEARED: Final = f"{DOMAIN}_avarie_cleared"
EVENT_FOLLOWED_RESOLVED: Final = f"{DOMAIN}_followed_resolved"

# Follow (watch an outage) services + storage
SERVICE_FOLLOW: Final = "follow_avarie"
SERVICE_UNFOLLOW: Final = "unfollow_avarie"
STORAGE_KEY: Final = f"{DOMAIN}.followed"
STORAGE_VERSION: Final = 1

# Deliverability / status buckets used by sensors and the card.
# These are *derived* classifications, not raw API fields.
UTILITY_HEATING: Final = "incalzire"
UTILITY_HOTWATER: Final = "apa_calda"

MANUFACTURER: Final = "CMTEB"
MODEL_SYSTEM: Final = "TermoAlert — sistem"
MODEL_LOCATION: Final = "TermoAlert — locatie"
