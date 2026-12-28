"""Constants of the Einsatzübergabe integration."""

from datetime import timedelta

DOMAIN = "einsatzuebergabe"
NAME = "Einsatzübergabe"

# The format of the messages, raised only if an older integration could not read them.
PROTOCOL_VERSION = 1

# The extension reports at least every five minutes. Two may get lost.
SILENCE_LIMIT = timedelta(minutes=12)

EVENT_STATUS = "status"
# What an automation can wait for. "status" is no event of its own.
EVENT_TYPES = ["alarm", "vehicle", "update", "end", "test"]

FAULT_NONE = "none"
FAULT_OTHER = "other"
# In the order in which the extension reports them, the most basic one first.
FAULTS = [
    FAULT_NONE,
    "access",
    "internal",
    "format",
    "login",
    "silent",
    "realtime",
    "check",
    "app",
    "mapping",
    "vehicles",
    FAULT_OTHER,
]
