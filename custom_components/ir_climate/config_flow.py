"""Config flow for IR Climate."""
from __future__ import annotations

from typing import Any

import probatio

from homeassistant.components.infrared import (
    DOMAIN as INFRARED_DOMAIN,
    async_get_emitters,
)
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.selector import (
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
)

from .const import (
    CONF_EMITTER,
    CONF_IFOLLOW_INTERVAL,
    CONF_MODEL,
    CONF_NAME,
    CONF_SENSOR,
    DEFAULT_IFOLLOW_INTERVAL,
    DEFAULT_NAME,
    DOMAIN,
    MAX_IFOLLOW_INTERVAL,
    MIN_IFOLLOW_INTERVAL,
)
from .models import DEFAULT_MODEL, MODELS


@callback
def _emitter_and_sensor(hass: HomeAssistant) -> dict:
    return {
        probatio.Required(CONF_EMITTER): EntitySelector(
            EntitySelectorConfig(
                domain=INFRARED_DOMAIN, include_entities=async_get_emitters(hass)
            )
        ),
        probatio.Optional(CONF_SENSOR): EntitySelector(
            EntitySelectorConfig(domain="sensor", device_class="temperature")
        ),
    }


@callback
def _user_schema(hass: HomeAssistant) -> probatio.Schema:
    return probatio.Schema(
        {
            probatio.Required(CONF_NAME, default=DEFAULT_NAME): TextSelector(),
            probatio.Required(CONF_MODEL, default=DEFAULT_MODEL): SelectSelector(
                SelectSelectorConfig(
                    options=[
                        SelectOptionDict(value=m.key, label=m.name)
                        for m in MODELS.values()
                    ],
                    mode=SelectSelectorMode.LIST,
                )
            ),
            **_emitter_and_sensor(hass),
        }
    )


class IrClimateOptionsFlow(OptionsFlow):
    """Per air conditioner settings that can change at any time."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        schema = probatio.Schema(
            {
                probatio.Required(
                    CONF_IFOLLOW_INTERVAL, default=DEFAULT_IFOLLOW_INTERVAL
                ): NumberSelector(
                    NumberSelectorConfig(
                        min=MIN_IFOLLOW_INTERVAL,
                        max=MAX_IFOLLOW_INTERVAL,
                        step=10,
                        unit_of_measurement="s",
                        mode=NumberSelectorMode.BOX,
                    )
                )
            }
        )
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                schema, self.config_entry.options
            ),
        )


class IrClimateConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the config flow.

    One entry is one air conditioner. Several units can share one emitter.
    """

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> IrClimateOptionsFlow:
        return IrClimateOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if not async_get_emitters(self.hass):
            return self.async_abort(reason="no_infrared_emitters")
        if user_input is not None:
            return self.async_create_entry(title=user_input[CONF_NAME], data=user_input)
        return self.async_show_form(step_id="user", data_schema=_user_schema(self.hass))

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        entry = self._get_reconfigure_entry()
        if not async_get_emitters(self.hass):
            return self.async_abort(reason="no_infrared_emitters")
        if user_input is not None:
            # an empty sensor field means "no sensor", so it must also leave the old value out
            data = {k: v for k, v in entry.data.items() if k != CONF_SENSOR}
            return self.async_update_reload_and_abort(entry, data={**data, **user_input})
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                probatio.Schema(_emitter_and_sensor(self.hass)), entry.data
            ),
        )
