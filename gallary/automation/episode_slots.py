"""KST storage keys shared by the producer, gallery transfer and YouTube."""
import json
import re
from pathlib import Path

SETTINGS = json.loads(Path(__file__).with_name("settings.json").read_text())
HOURS = {x["slot"]: int(x["time"].split(":")[0]) for x in SETTINGS["schedule"]}
if len(HOURS) != SETTINGS["dailyEpisodes"] or len(set(HOURS.values())) != len(HOURS):
    raise ValueError("Duplicate or missing KPOP schedule entries")
SLOTS = tuple(sorted(((hour, key) for key, hour in HOURS.items()), reverse=True))
SLOT_ID = re.compile(r"(\d{4}-\d{2}-\d{2})-(" + "|".join(map(re.escape,HOURS)) + ")")
