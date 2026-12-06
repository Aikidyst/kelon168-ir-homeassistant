"""Constants for the IR Climate integration."""

DOMAIN = "ir_climate"

CONF_EMITTER = "infrared_emitter_entity_id"
CONF_SENSOR = "temperature_sensor_entity_id"
CONF_MODEL = "model"
CONF_NAME = "name"

DEFAULT_NAME = "Air conditioner"

# I Follow / I Feel: how long the sensor has to stay unchanged before the new value is sent
# (the old KELON168 automation used 3 minutes, to avoid flooding the unit).
IFOLLOW_DEBOUNCE_SECONDS = 180
