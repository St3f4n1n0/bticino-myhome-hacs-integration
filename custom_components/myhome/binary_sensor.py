"""Support for MyHome binary sensors (dry contacts and motion sensors)."""
from datetime import datetime, timedelta, timezone
from homeassistant.components.binary_sensor import (
    DOMAIN as PLATFORM,
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.const import (
    CONF_NAME,
    CONF_MAC,
    CONF_ENTITIES,
    STATE_ON,
)
from homeassistant.core import callback
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.restore_state import RestoreEntity

from .OWNd.message import (
    OWNDryContactEvent,
    OWNDryContactCommand,
    OWNLightingCommand,
    MESSAGE_TYPE_MOTION,
    MESSAGE_TYPE_PIR_SENSITIVITY,
    MESSAGE_TYPE_MOTION_TIMEOUT,
    OWNLightingEvent,
)

from .const import (
    CONF_PLATFORMS,
    CONF_ENTITY,
    CONF_ENTITY_NAME,
    CONF_WHO,
    CONF_WHERE,
    CONF_MANUFACTURER,
    CONF_DEVICE_MODEL,
    CONF_DEVICE_CLASS,
    CONF_INVERTED,
    CONF_MOTION_TIMEOUT,
    DOMAIN,
    LOGGER,
)
from .myhome_device import MyHOMEEntity
from .gateway import MyHOMEGatewayHandler

SCAN_INTERVAL = timedelta(seconds=5)
PIR_SENSITIVITY = ["low", "medium", "high", "very high"]


async def async_setup_entry(hass, config_entry, async_add_entities):
    if PLATFORM not in hass.data[DOMAIN][config_entry.data[CONF_MAC]][CONF_PLATFORMS]:
        return True

    _binary_sensors = []
    _configured_binary_sensors = hass.data[DOMAIN][config_entry.data[CONF_MAC]][CONF_PLATFORMS][PLATFORM]

    for _binary_sensor in _configured_binary_sensors.keys():
        _who = int(_configured_binary_sensors[_binary_sensor][CONF_WHO])
        _device_class = _configured_binary_sensors[_binary_sensor][CONF_DEVICE_CLASS]
        if _who == 25:
            _binary_sensor = MyHOMEDryContact(
                hass=hass,
                device_id=_binary_sensor,
                who=_configured_binary_sensors[_binary_sensor][CONF_WHO],
                where=_configured_binary_sensors[_binary_sensor][CONF_WHERE],
                name=_configured_binary_sensors[_binary_sensor][CONF_NAME],
                entity_name=_configured_binary_sensors[_binary_sensor][CONF_ENTITY_NAME],
                inverted=_configured_binary_sensors[_binary_sensor][CONF_INVERTED],
                device_class=_device_class,
                manufacturer=_configured_binary_sensors[_binary_sensor][CONF_MANUFACTURER],
                model=_configured_binary_sensors[_binary_sensor][CONF_DEVICE_MODEL],
                gateway=hass.data[DOMAIN][config_entry.data[CONF_MAC]][CONF_ENTITY],
            )
            _binary_sensors.append(_binary_sensor)
        elif _who == 9:
            _binary_sensor = MyHOMEAuxiliary(
                hass=hass,
                device_id=_binary_sensor,
                who=_configured_binary_sensors[_binary_sensor][CONF_WHO],
                where=_configured_binary_sensors[_binary_sensor][CONF_WHERE],
                name=_configured_binary_sensors[_binary_sensor][CONF_NAME],
                entity_name=_configured_binary_sensors[_binary_sensor][CONF_ENTITY_NAME],
                inverted=_configured_binary_sensors[_binary_sensor][CONF_INVERTED],
                device_class=_device_class,
                manufacturer=_configured_binary_sensors[_binary_sensor][CONF_MANUFACTURER],
                model=_configured_binary_sensors[_binary_sensor][CONF_DEVICE_MODEL],
                gateway=hass.data[DOMAIN][config_entry.data[CONF_MAC]][CONF_ENTITY],
            )
            _binary_sensors.append(_binary_sensor)
        elif _who == 1 and _device_class == BinarySensorDeviceClass.MOTION:
            _binary_sensor = MyHOMEMotionSensor(
                hass=hass,
                device_id=_binary_sensor,
                who=_configured_binary_sensors[_binary_sensor][CONF_WHO],
                where=_configured_binary_sensors[_binary_sensor][CONF_WHERE],
                name=_configured_binary_sensors[_binary_sensor][CONF_NAME],
                entity_name=_configured_binary_sensors[_binary_sensor][CONF_ENTITY_NAME],
                inverted=_configured_binary_sensors[_binary_sensor][CONF_INVERTED],
                device_class=_device_class,
                manufacturer=_configured_binary_sensors[_binary_sensor][CONF_MANUFACTURER],
                model=_configured_binary_sensors[_binary_sensor][CONF_DEVICE_MODEL],
                gateway=hass.data[DOMAIN][config_entry.data[CONF_MAC]][CONF_ENTITY],
                timeout=_configured_binary_sensors[_binary_sensor].get(CONF_MOTION_TIMEOUT),
            )
            _binary_sensors.append(_binary_sensor)

    async_add_entities(_binary_sensors)


async def async_unload_entry(hass, config_entry):
    if PLATFORM not in hass.data[DOMAIN][config_entry.data[CONF_MAC]][CONF_PLATFORMS]:
        return True

    _configured_binary_sensors = hass.data[DOMAIN][config_entry.data[CONF_MAC]][CONF_PLATFORMS][PLATFORM]

    for _binary_sensor in _configured_binary_sensors.keys():
        del hass.data[DOMAIN][config_entry.data[CONF_MAC]][CONF_PLATFORMS][PLATFORM][_binary_sensor]


class MyHOMEDryContact(MyHOMEEntity, BinarySensorEntity):
    def __init__(
        self,
        hass,
        name: str,
        entity_name: str,
        device_id: str,
        who: str,
        where: str,
        inverted: bool,
        device_class: str,
        manufacturer: str,
        model: str,
        gateway: MyHOMEGatewayHandler,
    ):
        super().__init__(
            hass=hass,
            name=name,
            platform=PLATFORM,
            device_id=device_id,
            who=who,
            where=where,
            manufacturer=manufacturer,
            model=model,
            gateway=gateway,
        )

        self._inverted = inverted

        self._attr_device_class = device_class
        self._attr_name = entity_name if entity_name else self._attr_device_class.replace("_", " ").capitalize()

        self._attr_unique_id = f"{gateway.mac}-{self._device_id}-{self._attr_device_class}"

        self._attr_is_on = False
        self._attr_extra_state_attributes = {"Sensor": f"({self._where[0]}){self._where[1:]}"}

    async def async_added_to_hass(self):
        """When entity is added to hass."""
        self._hass.data[DOMAIN][self._gateway_handler.mac][CONF_PLATFORMS][self._platform][self._device_id][CONF_ENTITIES][self._attr_device_class] = self
        await self.async_update()

    async def async_will_remove_from_hass(self):
        """When entity is removed from hass."""
        if self._attr_device_class in self._hass.data[DOMAIN][self._gateway_handler.mac][CONF_PLATFORMS][self._platform][self._device_id][CONF_ENTITIES]:
            del self._hass.data[DOMAIN][self._gateway_handler.mac][CONF_PLATFORMS][self._platform][self._device_id][CONF_ENTITIES][self._attr_device_class]

    async def async_update(self):
        """Update the entity.

        Only used by the generic entity update service.
        """
        await self._gateway_handler.send_status_request(OWNDryContactCommand.status(self._where))

    def handle_event(self, message: OWNDryContactEvent):
        """Handle an event message."""
        LOGGER.debug(
            "%s %s",
            self._gateway_handler.log_id,
            message.human_readable_log,
        )
        self._attr_is_on = message.is_on != self._inverted
        self.async_schedule_update_ha_state()


class MyHOMEAuxiliary(MyHOMEEntity, BinarySensorEntity):
    def __init__(
        self,
        hass,
        name: str,
        entity_name: str,
        device_id: str,
        who: str,
        where: str,
        inverted: bool,
        device_class: str,
        manufacturer: str,
        model: str,
        gateway: MyHOMEGatewayHandler,
    ):
        super().__init__(
            hass=hass,
            name=name,
            platform=PLATFORM,
            device_id=device_id,
            who=who,
            where=where,
            manufacturer=manufacturer,
            model=model,
            gateway=gateway,
        )

        self._inverted = inverted

        self._attr_device_class = device_class
        self._attr_name = entity_name if entity_name else self._attr_device_class.replace("_", " ").capitalize()

        self._attr_unique_id = f"{gateway.mac}-{self._device_id}-{self._attr_device_class}"

        self._attr_is_on = False
        self._attr_extra_state_attributes = {"Auxiliary channel": self._where}

    async def async_added_to_hass(self):
        """When entity is added to hass."""
        self._hass.data[DOMAIN][self._gateway_handler.mac][CONF_PLATFORMS][self._platform][self._device_id][CONF_ENTITIES][self._attr_device_class] = self
        await self.async_update()

    async def async_will_remove_from_hass(self):
        """When entity is removed from hass."""
        if self._attr_device_class in self._hass.data[DOMAIN][self._gateway_handler.mac][CONF_PLATFORMS][self._platform][self._device_id][CONF_ENTITIES]:
            del self._hass.data[DOMAIN][self._gateway_handler.mac][CONF_PLATFORMS][self._platform][self._device_id][CONF_ENTITIES][self._attr_device_class]

    async def async_update(self):
        """AUX sensors are read only and cannot be queried, no async_update implementation."""

    def handle_event(self, message: OWNDryContactEvent):
        """Handle an event message."""
        LOGGER.debug(
            "%s %s",
            self._gateway_handler.log_id,
            message.human_readable_log,
        )
        self._attr_is_on = message.is_on != self._inverted
        self.async_schedule_update_ha_state()


class MyHOMEMotionSensor(MyHOMEEntity, BinarySensorEntity, RestoreEntity):
    def __init__(
        self,
        hass,
        name: str,
        entity_name: str,
        device_id: str,
        who: str,
        where: str,
        inverted: bool,
        device_class: str,
        manufacturer: str,
        model: str,
        gateway: MyHOMEGatewayHandler,
        timeout: int | None = None,
    ):
        super().__init__(
            hass=hass,
            name=name,
            platform=PLATFORM,
            device_id=device_id,
            who=who,
            where=where,
            manufacturer=manufacturer,
            model=model,
            gateway=gateway,
        )

        self._inverted = inverted
        self._attr_force_update = False
        self._last_updated = None
        # A configured timeout wins over anything reported by the bus: a
        # sensor driving a dedicated (unused) address has no device answering
        # the motion-timeout query, so the value can only come from the user.
        self._configured_timeout = (
            timedelta(seconds=timeout) if timeout is not None else None
        )
        self._timeout = self._configured_timeout or timedelta(seconds=300)

        self._attr_device_class = device_class
        self._attr_name = entity_name if entity_name else self._attr_device_class.replace("_", " ").capitalize()

        self._attr_unique_id = f"{gateway.mac}-{self._device_id}-{self._attr_device_class}"
        # Cleared by an exact one-shot timer instead of being polled every
        # SCAN_INTERVAL: the entity goes off `timeout` after the last motion,
        # not up to 5 s later, and does no work while nothing happens.
        self._attr_should_poll = False
        self._clear_timer = None
        self._attr_is_on = None
        self._attr_extra_state_attributes = {
            "A": where[: len(where) // 2],
            "PL": where[len(where) // 2 :],
            "Timeout": self._timeout.total_seconds(),
            "Sensitivity": PIR_SENSITIVITY[1],
        }

    async def async_added_to_hass(self):
        """When entity is added to hass."""
        self._hass.data[DOMAIN][self._gateway_handler.mac][CONF_PLATFORMS][self._platform][self._device_id][CONF_ENTITIES][self._attr_device_class] = self
        await self._gateway_handler.send_status_request(OWNLightingCommand.get_pir_sensitivity(self._where))
        # A configured timeout always wins, so asking the device is pointless.
        if self._configured_timeout is None:
            await self._gateway_handler.send_status_request(OWNLightingCommand.get_motion_timeout(self._where))
        state = await self.async_get_last_state()
        if state:
            self._attr_is_on = state.state == STATE_ON
            self._last_updated = state.last_updated
        # A motion that was still on when Home Assistant stopped either has
        # expired meanwhile or gets a timer for the time it has left.
        self._reschedule_clear()

    async def async_will_remove_from_hass(self):
        """When entity is removed from hass."""
        self._cancel_clear_timer()
        if self._attr_device_class in self._hass.data[DOMAIN][self._gateway_handler.mac][CONF_PLATFORMS][self._platform][self._device_id][CONF_ENTITIES]:
            del self._hass.data[DOMAIN][self._gateway_handler.mac][CONF_PLATFORMS][self._platform][self._device_id][CONF_ENTITIES][self._attr_device_class]

    def _no_motion_state(self) -> bool:
        """State shown when no motion is present (honours `inverted`)."""
        return self._inverted

    def _cancel_clear_timer(self) -> None:
        if self._clear_timer is not None:
            self._clear_timer()
            self._clear_timer = None

    def _reschedule_clear(self) -> None:
        """Arm the clear timer for whatever is left of the timeout."""
        self._cancel_clear_timer()
        if self._attr_is_on == self._no_motion_state() or self._last_updated is None:
            return
        remaining = (
            self._last_updated + self._timeout - datetime.now(timezone.utc)
        ).total_seconds()
        if remaining <= 0:
            self._attr_is_on = self._no_motion_state()
            return
        self._clear_timer = async_call_later(self._hass, remaining, self._async_clear)

    @callback
    def _async_clear(self, _now) -> None:
        """Timeout elapsed with no new motion: clear the sensor."""
        self._clear_timer = None
        self._attr_is_on = self._no_motion_state()
        self.async_write_ha_state()

    def handle_event(self, message: OWNLightingEvent):
        """Handle an event message."""
        if message.message_type not in [
            MESSAGE_TYPE_MOTION,
            MESSAGE_TYPE_MOTION_TIMEOUT,
            MESSAGE_TYPE_PIR_SENSITIVITY,
        ]:
            return True

        LOGGER.debug(
            "%s %s",
            self._gateway_handler.log_id,
            message.human_readable_log,
        )
        if message.message_type == MESSAGE_TYPE_MOTION:
            if message.motion:
                # Motion (WHAT 34): on, and the timeout restarts from now.
                self._attr_is_on = not self._no_motion_state()
                self._last_updated = datetime.now(timezone.utc)
                self._reschedule_clear()
            else:
                # End of motion (WHAT 34's counterpart, WHAT 39) sent by
                # stand-alone PIRs: clear at once instead of waiting.
                self._cancel_clear_timer()
                self._attr_is_on = self._no_motion_state()
                self._last_updated = datetime.now(timezone.utc)
        elif message.message_type == MESSAGE_TYPE_MOTION_TIMEOUT:
            if self._configured_timeout is None:
                self._timeout = message.motion_timeout + timedelta(seconds=15)
                self._attr_extra_state_attributes["Timeout"] = self._timeout.total_seconds()
                # A timeout learnt while motion is on applies to that motion too.
                self._reschedule_clear()
        elif message.message_type == MESSAGE_TYPE_PIR_SENSITIVITY:
            self._attr_extra_state_attributes["Sensitivity"] = PIR_SENSITIVITY[message.pir_sensitivity]
        # Only motion events move `_last_updated`: sensitivity and timeout
        # replies used to restart the countdown without any motion.
        self._attr_force_update = True
        self.async_write_ha_state()
        self._attr_force_update = False
