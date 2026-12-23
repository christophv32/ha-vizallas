"""Constants for the Vízállás integration."""
from datetime import timedelta

DOMAIN = "vizallas"
VERSION = "0.1.0"

CONF_STATIONS = "stations"
UPDATE_INTERVAL = timedelta(minutes=30)

EVENT_GRADE = f"{DOMAIN}_keszultseg"
CARD_URL = f"/{DOMAIN}/vizallas-card.js"
ATTRIBUTION = "Forrás: Országos Vízügyi Főigazgatóság, data.vizugy.hu (tájékoztató jellegű, ellenőrizetlen adat)"
