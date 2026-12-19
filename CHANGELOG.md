# Changelog

## Unreleased

- sensor names no longer repeat the device name (`Sensor X Sensor X Illuminance`
  → `Sensor X Illuminance`): with `has_entity_name` Home Assistant already
  prefixes it. Applies to power, energy, temperature and illuminance sensors;
  existing entity IDs are kept by the entity registry.

## 1.2.1 (2026-12-19)

Log clean-up and illuminance for sensors on a dedicated address, from a bus
trace on a MyHomeServer1 with an HS4659 on a spare A/PL (`1015`).

### Motion and light sensors

- **sensor replies sent with WHERE 0 are attributed to the queried address.**
  A PIR/light sensor configured on an address with no actuator answers
  sensitivity, illuminance and timeout queries as `*#1*0*5*3##`,
  `*#1*0*6*0##` and `*#1*0*7*0*0*30##`, and the gateway refuses the query
  itself. Commands are sent one at a time, so a WHERE 0 reply with the
  dimension of the query in flight (within 5 s) now reaches the sensor's
  entities. An `illuminance` sensor on WHO 1 / the same WHERE therefore works
  for such sensors.
- the gateway's refusal of those three optional queries is logged at debug
  level and no longer retried: each one used to produce three ERROR lines.
- a motion entity with a configured `timeout` no longer asks the device for
  its timeout, since the configured value always wins.

### Lighting

- fixed `Error processing message` with a `TypeError` on any WHO 1 dimension
  reply with WHERE 0 or an area WHERE: it was handled as a general/area on/off
  event and failed reading an on/off state it does not have. Such replies are
  no longer fired as `myhome_general_light_event` either.

### Climate

- removed the dimension 11 fan speed query added in 1.1.6. MyHomeServer1
  refuses `*#4*ZONE*11##` on every zone: three ERROR lines per fan coil zone
  at every start-up, each holding the command queue for several seconds. The
  fan mode still comes from bus pushes and is restored across restarts.

## 1.2.0 (2026-12-19)

Fixes ported from upstream `OpenWebNet-HA/MyHOME` 2.0.x where they apply to
this codebase, plus Home Assistant deprecation clean-up on top of the 1.1.8
startup fix.

### Climate

- **fan coils on MyHomeServer1 / F461 no longer show as running when they
  are off.** Dimension 19 and 20 output codes 14–16 (extended fan-coil OFF
  speeds) and 100 (proportional 0–10 V output at 0 %) were read through the
  generic "value − 5 = fan speed" rule and became a fan running at speed 9–11
  or 95, so `hvac_action` reported heating/cooling on an idle zone. They now
  decode as stopped, as upstream does since 2.0.0.
- dimension 19 no longer lets one side overwrite the other: a stopped cooling
  fan used to clear an open heating valve (and vice versa), reporting the zone
  idle. The zone is now active when either side's valve or fan runs.

### Motion sensors

- WHAT `39` (end of motion, sent by stand-alone PIR detectors) clears the
  motion entity at once instead of waiting for the timeout.
- the timeout runs on an exact one-shot timer restarted by every motion,
  replacing the 5-second polling: the entity goes off exactly `timeout` after
  the last motion. A motion still on at restart is cleared or given the time
  it has left.
- sensitivity and timeout replies from the device no longer restart the
  countdown; only motion does.

### Covers

- a keypad or scenario stop that MyHomeServer1 relays only as a command
  translation (`*2*1000#0*WHERE##`) now stops the cover. Like every other
  translation it used to be ignored, leaving the cover shown as opening or
  closing.

### Security

- `myhome.send_message`, `myhome.sync_time`, `myhome.discover_devices` and
  `myhome.set_discovery_by_activation` refuse interactive calls from
  non-admin users. Automations and system calls are unaffected.
- the web panel API endpoints (listing, adding and removing devices, discovery)
  require an administrator. The panel was already admin-only, but its API was
  reachable by any authenticated user.

### Home Assistant compatibility

- devices link to the gateway with `via_device_id` on Home Assistant 2026.8+,
  replacing the identifier-based `via_device` that 2026.8 deprecated (custom
  integrations get a warning until it stops working in 2027.8). Older versions
  keep `via_device`.
- `myhome.sync_time` uses Home Assistant's loaded time zone instead of building
  a `ZoneInfo` from its name, which read tzdata from disk inside the event loop.

## 1.1.8 (2026-12-07)

Fixes the integration failing to start on **Home Assistant 2026.12** with
`TypeError: Device registry field manufacturer must be a string, got list`.
No configuration change is needed.

- **gateways added by hand stored their descriptive fields as lists.** The
  manual gateway step of the config flow set `manufacturer`,
  `manufacturerURL`, `modelNumber`, `UDN` and the SSDP fields to one-item
  tuples (`("BTicino S.p.A.",)`), which the config entry storage saves as
  lists. Older releases of Home Assistant accepted a list as the gateway
  device's manufacturer; 2026.12 validates device registry fields and
  rejects it, so the entry failed to set up. Gateways found by SSDP
  discovery were not affected.
- the config flow now stores plain values, existing entries are migrated to
  plain values on startup, and the gateway handler unwraps any leftover
  one-item list before it reaches the device registry.
- checked the integration against the other APIs Home Assistant has
  deprecated (static paths, options flow `config_entry`, registry mappings,
  `async_forward_entry_setups`): nothing else needs changing for 2026.12.

## 1.1.7 (2026-09-06)

Fixes the integration failing to start on **Home Assistant 2026.9**. Stable on
2026.8 and earlier; no configuration change is needed.

### Configuration validation

- **the platform schemas no longer rely on being called as nested schemas.**
  The per-platform schemas were `Schema` subclasses whose `__call__` did the
  work the rest of the integration depends on: re-keying every device to
  `{who}-{where}` — which is what `unique_id`s are built from — and adding the
  derived keys `entities`, `icon`, `icon_on`, `entity_name` and `model`.
  Home Assistant 2026.9 replaced voluptuous with probatio, whose
  voluptuous-compatibility shim compiles nested `Schema` declarations
  directly, so that override no longer runs. The same root cause was fixed
  upstream in `OpenWebNet-HA/MyHOME` 0.9.4 (PR #223). The data still validated, so
  the failure was silent and downstream: device keys stayed raw, every
  platform raised `KeyError` (`entities`, `icon`, `entity_name`) and the entry
  failed to set up. Entities that did get created came up with new unique_ids
  and duplicate `_2` entity_ids.
- the post-processing now lives in plain functions applied by
  `MyHomeConfigSchema`, which the integration calls directly, so it runs
  exactly once with both probatio and classic voluptuous. It is not
  idempotent — a central climate zone would gain a second `#0#` prefix — which
  is why the nested schemas no longer do it themselves.
- verified against a real stored configuration: light, switch, cover, climate
  and sensor devices are re-keyed to the same identifiers as before, so
  entities keep their entity_id and history.

### Housekeeping

- replaced `device_registry.devices` with `dr.async_entries_for_config_entry`.
  Home Assistant deprecated using the registry as a mapping and it stops
  working in 2027.9.0.

## 1.1.6 (2026-08-15)

Follow-up to 1.1.5: the fan control could set a speed but never showed the
current one.

### Climate

- **the current fan speed is now reported.** Dimension-11 events
  (`*#4*<zone>*11*<speed>##`) were parsed but carried no message type, and the
  climate entity dispatches on exactly that, so they were dropped: the speed
  was only ever picked up indirectly from the valve status (dimension 19),
  which not every zone sends. They now carry a dedicated `fan_speed` type and
  are handled on their own.
- the new branch updates only the fan attributes. Reusing the existing
  "action" handling would have been shorter but would have read the speed as a
  valve state and reported a heating/cooling action that is not happening.
- **the last known speed is restored across restarts.** Some zones publish
  their fan speed only when it changes: neither the general status request nor
  an explicit dimension 11 or 19 query returns it on demand (verified on a
  live fan coil zone — dimension 11 goes unanswered and dimension 19 replies
  with valve states only). The fan mode therefore showed as unknown after
  every restart until someone happened to change the speed. It is now restored
  from the previous state, and anything the bus pushes afterwards takes
  precedence.
- zones with fan support also send `*#4*<zone>*11##` when the entity is added.
  It goes unanswered on the zone tested here, but it is the natural query and
  costs a single frame; where a zone does answer it, the real speed shows up
  immediately instead of the restored one.

## 1.1.5 (2026-08-15)

### Climate

- **fan coil speed can now be set.** Zones with fan support expose the
  standard Home Assistant fan control (`auto`, `low`, `medium`, `high`),
  sending `*#4*<zone>*#11*<speed>##`. Until now the fan speed was only parsed
  from the bus, never surfaced (`ClimateEntityFeature.FAN_MODE` was never set)
  and never settable — `async_set_fan_mode` was commented out and OWNd had no
  command for it.
- the write scale mirrors the one the zone already reports in its
  dimension-11 events: 0 auto, 1 low, 2 medium, 3 high.
- there is deliberately no "off" fan mode: switching the zone off is what
  `HVACMode.OFF` is for, and an off fan mode would duplicate it. A fan the bus
  reports as stopped leaves the last known speed shown rather than an invalid
  mode.
- unchanged for zones without fan coils: fan support is opt-in per device
  (`fan: true`, default `false`), so nothing new appears on radiator or
  underfloor zones.

### Web panel

- the climate `fan` flag now defaults to **off** in the manual add form, in
  the discovery candidates and in the API, matching the YAML schema. It used
  to default to on, which was harmless while the flag did nothing but would
  now add a fan control to every zone added from the panel, fan coil or not.
- **climate flags are now editable in place.** Configured zones show
  `heat`/`cool`/`fan`/`standalone` as checkboxes with a Save button, so
  enabling the fan control on an existing zone no longer means deleting and
  recreating it. Saving reloads the config entry, so the new capabilities
  appear without restarting Home Assistant.

## 1.1.4.1 (2026-07-28)

Follow-up to 1.1.4, fixing two problems found while configuring a motion
sensor from the panel.

### Web panel

- text fields no longer lose focus while typing. The panel re-rendered its
  whole DOM on every `hass` assignment — that is, on every state change of
  every entity — so on a busy system the input being typed into was destroyed
  and recreated a few characters at a time. The panel does not display entity
  states, so it now renders once and then only on explicit user actions.
- a motion sensor configured as a WHO 1 `binary_sensor` is no longer proposed
  by the discovery as a "new light". Motion sensors share the WHO 1 address
  space with lights, and a PIR driving a dedicated address announces itself
  with WHAT 34: importing it as a light would create an entity that can never
  turn on. Same treatment already applied to switches in 1.1.2.

### Motion sensors

- motion binary sensors accept an optional `timeout` (5-3600 seconds),
  configurable from the panel, controlling how long the entity stays `on`
  after the last detection. A configured value always wins over the one
  reported by the bus: a sensor driving a dedicated (unused) address has no
  device answering the motion-timeout query, so previously the entity was
  stuck on the built-in default regardless of the timer set on the sensor.
- the built-in default is now **300s** (was 315s) and is still used when no
  timeout is configured and the device does not report one.

## 1.1.4 (2026-07-28)

### Web panel

- the `binary_sensor` platform can now be configured from the web panel:
  it is selectable in the manual add form, with a WHO selector (25 dry
  contact, 1 motion sensor, 9 auxiliary), the full list of supported device
  classes and an `inverted` flag. Configured binary sensors are listed and
  removable like any other device. Previously the platform existed in the
  integration but was only reachable through the one-time YAML import, so on
  installs already migrated to storage it could not be configured at all.
- WHO 1 endpoints are accepted only with the `motion` device class, which is
  the only combination `binary_sensor.py` instantiates; any other class is
  rejected with an explicit message instead of being silently persisted
  without producing an entity.

- the panel script URL now carries the integration version as a query
  parameter, so browsers stop serving a cached copy of the panel after an
  update (previously a manual hard-refresh was needed to see new features).

### Naming

- the sidebar entry and the panel header now read simply **bticino MyHome**,
  dropping the "Unofficial Integration" suffix. After updating, hard-refresh
  the panel page (Ctrl+F5) to drop the cached panel script.

## 1.1.3 (2026-07-09)

Connection resilience and cleaner heating-message handling.

### Connection stability

- TCP keepalive is now enabled on both the event and command sessions.
  MyHome gateways (and any intervening router/NAT) can silently drop an idle
  connection without sending a FIN/RST; the blocking read on the event
  session would then hang indefinitely, freezing all pushed state updates
  until a manual reload. The kernel now probes idle connections (first probe
  after 60s, then every 10s, dropped after 3 unanswered probes), so a dead
  peer is detected in ~90s and the listening loop reconnects on its own with
  the existing backoff. The same protection reduces the churn on the command
  session that surfaced as repeated "Reconnecting and retrying" warnings.

### Heating

- WHO 4 dimension-writing frames the integration does not act on (such as
  dimension 17, a write-echo periodically broadcast by a thermostat or
  central unit) are no longer reported as "Unsupported message type"
  warnings. They are now traced as an "Unhandled heating command" (INFO on
  first sight, then DEBUG, rate-limited). The affected zone's actual state
  keeps arriving through the frames that are already handled, so no
  functionality changes.

## 1.1.2 (2026-07-07)

- web panel: switch platform is now fully supported (listing, manual
  add/remove). Configured switches are counted and, being WHO 1 devices,
  are no longer proposed by the discovery as "new lights".

## 1.1.1 (2026-07-07)

Critical fix for the first-boot migration.

- the one-time YAML import failed for the standard legacy layout
  (named gateway section such as `server1:` with an inner `mac:` field)
  and silently persisted an empty configuration, leaving all entities
  unavailable. The gateway section is now matched by inner MAC as well,
  and an empty fallback is no longer persisted, so the import retries
  at the next boot.
- recovery for affected installs: with Home Assistant stopped, delete
  `.storage/myhome_config`, then start again.

## 1.1.0 (2026-07-07)

Stability and correctness release, addressing the findings of a full code
audit. No breaking changes; domain, unique_ids and entity_ids are unchanged.

### Connection stability

- `connect()` now raises on exhausted retries instead of silently returning:
  a refusing/unreachable gateway no longer causes a CPU busy-loop with the
  integration stuck in a fake "connected" state (C1)
- previous socket is closed before every reconnection: no more file
  descriptor leaks and stale sessions accumulating on the gateway (A3)
- single reconnection point with exponential backoff; the event reader no
  longer reconnects on its own (A4)
- backoff is applied also when the connection drops after a successful
  connect (A5)
- refused connections during setup produce a clean "retrying" state instead
  of an unhandled TypeError (A6)
- connection errors are no longer masked as "no data" (M12)

### Parsing and runtime resilience

- temperature values now honor the OWN sign digit: sub-zero readings are no
  longer reported as positive (M1)
- a malformed or unexpected bus message no longer tears down the event
  session; it is logged and skipped (M4, M5)
- failed outgoing commands are retried at most 3 times instead of being
  re-queued forever (M6)
- unload/reload now waits for worker termination (M7)
- log filters are cleaned up on failed setups (no leak) (M8)

### Entity fixes

- switch: status refresh now uses the full WHERE including the bus
  interface, like light already did (M3)
- climate: no crash when no target temperature is known; no unexpected
  zone activation when setting temperature while OFF (M9)
- sensor: legacy POWER unique_id migration now targets the mac-prefixed
  format instead of orphaning the entity (A1)

### Housekeeping

- manifest: `iot_class` corrected to `local_push`, repository references
  aligned (M10)
- dependencies: `python-dateutil` pinned, `pytz` replaced with stdlib
  `zoneinfo` (M11)
- password field in the UI is now masked and never prefilled (B1)
- removed latent debug `print()` of password material (B2)
- web panel no longer echoes internal validation errors to clients (B4)
- added `strings.json` (B7), updated GitHub Actions (B8), standard
  `async_unload_platforms` (B9)
- normalized line endings via `.gitattributes`
- new documentation: configuration, migration from anotherjulien/MyHOME,
  troubleshooting

## 1.0.0

Initial release of this fork (based on xmavgithub's work at the last
`myhome`-domain commit, with OWNd 0.7.49 vendored and llellouc's
resilience fixes applied).
