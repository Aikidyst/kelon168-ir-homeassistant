"""Config flow for IR Climate."""
from __future__ import annotations

from typing import Any

import probatio

from homeassistant.components.infrared import (
    DOMAIN as INFRARED_DOMAIN,
    async_get_emitters,
)
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.selector import (
    EntitySelector,
    EntitySelectorConfig,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
)

from .const import CONF_EMITTER, CONF_MODEL, CONF_NAME, CONF_SENSOR, DEFAULT_NAME, DOMAIN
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


class IrClimateConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the config flow.

    One entry is one air conditioner. Several units can share one emitter.
    """

    VERSION = 1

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
            return self.async_update_reload_and_abort(
                entry, data_updates=user_input
            )
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                probatio.Schema(_emitter_and_sensor(self.hass)), entry.data
            ),
        )
