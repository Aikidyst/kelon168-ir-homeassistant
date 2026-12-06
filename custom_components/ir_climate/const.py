"""Constants for the IR Climate integration."""

DOMAIN = "ir_climate"

CONF_EMITTER = "infrared_emitter_entity_id"
CONF_SENSOR = "temperature_sensor_entity_id"
CONF_MODEL = "model"
CONF_NAME = "name"
CONF_IFOLLOW_INTERVAL = "ifollow_interval"

DEFAULT_NAME = "Air conditioner"

# I Follow / I Feel: a changed sensor value is sent to the unit at most once per interval
# (seconds); the interval is an option of each entry.
DEFAULT_IFOLLOW_INTERVAL = 180
MIN_IFOLLOW_INTERVAL = 30
MAX_IFOLLOW_INTERVAL = 1800
