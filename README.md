# Codex Home Assistant MCP

A read-only MCP server that allows Codex and other MCP-compatible
clients to inspect, diagnose, and understand a Home Assistant
installation.

## Current version

0.10.1

## Features

### Connectivity

- REST API health check
- Authenticated WebSocket health check

### Entities

- List entity states
- List entities by domain
- Inspect a specific entity
- Read the Home Assistant entity registry
- Bounded MCP responses
- Search by name/ID, domain, device, area, floor, integration,
  state, and availability
- Include current-state-only entities alongside enabled registry entities

### Devices

- Read the Home Assistant device registry
- Resolve entity-to-device relationships
- Search by name/ID, area, floor, integration, and derived availability

### Areas

- Read the Home Assistant area registry
- Find entities belonging to an area
- Resolve direct entity-area assignments
- Resolve area assignments inherited from devices
- Preserve entity-level area overrides

### Floors

- Read the Home Assistant floor registry
- Resolve area-to-floor relationships
- Find entities belonging to a floor
- Combine multiple areas belonging to the same floor
- Preserve entity-level area overrides while resolving floor membership

### Automations

- List automations
- Inspect current automation state
- Inspect history
- Inspect logbook
- Combined automation diagnostics

### Scripts

- List Home Assistant scripts

### Configuration

- Read Home Assistant configuration metadata
- Run Home Assistant's full configuration validation

### Services

- List registered services
- Service execution remains disabled

### Discovery

- Build one normalized snapshot from states and the entity, device, area,
  floor, and config-entry registries
- Search entities and devices with AND-combined filters
- Return a compact, bounded home-topology summary
- Report complete and returned result counts after filtering
- Exclude raw state attributes, registry identifiers and connections,
  configuration URLs, and credentials from discovery responses

### Relationship-aware diagnostics

- `diagnose_entity` reconciles current state, registry presence, device,
  effective area and floor, sibling entities, and conservative findings.
- `diagnose_device` summarizes related entities, domains, integrations,
  aggregate health, and relationship findings.
- `diagnose_area` summarizes direct devices, effective-area entities,
  domains, floor relationships, and findings.

Diagnostics are read-only and use the full entity registry internally.
Their responses use `entity_scope = full_registry_and_current_states` but
never return raw full-registry or config-entry payloads. Existing discovery
and search tools retain their `list_for_display` scope and behavior.

### Home health overview

`summarize_home_health` returns a compact relationship-aware overview of
modeled Home Assistant health. Its conceptual signature is:

```python
summarize_home_health(
    area: str | None = None,
    floor: str | None = None,
    domain: str | None = None,
    limit: int = 50,
)
```

The default scope is the full installation. Area, floor, and domain filters
are optional and combine with AND semantics. Areas and floors accept an exact
ID or a case-insensitive exact name. Entity membership uses the effective
area, so an explicit entity-area assignment overrides the device area and
determines the entity's floor. Device health is calculated from entities in
the requested scope.

Health findings and affected area, floor, and domain summaries are sorted
deterministically before slicing. Bounded collections include exact
`total_*` and `returned_*` metadata. When every scoped observable entity for
a device is unavailable or has no state, one device-level finding can replace
redundant child findings while exact underlying counts remain available.
Partial devices retain their problematic child findings.

## Safety

Version 0.10.1 remains operationally read-only.

It cannot:

- turn devices on or off
- call Home Assistant services
- modify entity states
- modify registries
- modify automations
- modify scripts
- modify dashboards
- restart Home Assistant

## Architecture

```text
Codex
  |
  | MCP / stdio
  |
ha-mcp
  |
  +---------- REST API
  |
  +---------- WebSocket API
  |
Home Assistant
  |
  +---------- Config Entries
  |
  +---------- Floor Registry
  |
  +---------- Area Registry
  |
  +---------- Device Registry
  |
  +---------- Entity Registry
```

## Topology resolution

Home Assistant topology is resolved hierarchically.

```text
Floor
  |
  +--> Area
         |
         +--> Device
                |
                +--> Entity
```

An entity can override its device's area assignment.

Effective entity area resolution is:

```text
Entity has explicit area?
  |
  +-- yes --> use entity area
  |
  +-- no ---> use device area, if available
```

Floor membership is then determined from the entity's effective area.

This means an entity directly assigned to an area on another floor
does not inherit the floor of its device.

The internal `TopologySnapshot` performs this join once per discovery
request and provides the shared resolution used by area lookup, floor
lookup, entity search, device search, and topology summaries.

Discovery responses use the scope marker:

```text
entity_scope = enabled_registry_and_current_states
```

Home Assistant's display registry can omit disabled registry entities.
Current-state-only entities are still included, while registry entities
without a current state are reported with `availability = no_state`.
Only the exact state `unavailable` is treated as unavailable; `unknown`
remains available for discovery purposes.

## Diagnostic model

Diagnostic findings are deliberately conservative. All current findings use
`warning` severity; `issue_counts.error` remains in the response schema for
stability and possible future use. An unavailable entity is an observed
condition, not a diagnosis of its root cause, and `unknown` is not treated as
unavailable.

Disabled entities, runtime-only entities, and missing optional device, area,
or floor assignments are not automatically issues. A missing referenced
object is reported only when the corresponding registry source completed
successfully. Partial results report `diagnostic_complete` and normalized
`incomplete_sources` without exposing raw exceptions.

Device responses report `aggregate_health` as:

- `healthy`: all observable enabled entities are available.
- `partial`: available entities coexist with unavailable or `no_state`
  entities.
- `unavailable`: none are available and at least one is unavailable.
- `no_state`: enabled registry entities exist but none has runtime state.
- `indeterminate`: required state or registry information is incomplete.
- `empty`: the device has no observable enabled entities; this is not a
  failure.

### Health status and findings

The home health overview reports one of three statuses:

- `healthy`: no modeled problem was observed in the requested scope. This
  does not guarantee that every integration, physical device, or external
  service is functioning.
- `attention`: one or more modeled operational or structural findings exist.
- `indeterminate`: required health data is incomplete.

`diagnostic_complete` is separate from `health_status`. A false value means
at least one diagnostic source was unavailable, but the remaining data may
still determine operational health. For example, an unavailable config-entry
source suppresses config-entry-dependent structural findings without by
itself forcing `health_status = indeterminate`.

Operational finding codes are:

- `entity_unavailable`
- `entity_no_state`
- `device_scope_unavailable`
- `device_scope_no_state`

Structural finding codes are:

- `missing_referenced_device`
- `missing_referenced_area`
- `missing_referenced_floor`
- `unresolved_config_entry_reference`

All current findings are warnings and report observed conditions, not root
causes. An `unknown` entity is not unavailable. An enabled registry entity
without runtime state is `no_state`; a disabled registry entity is not a
`no_state` operational problem. Runtime-only entities, empty or disabled-only
devices, and missing optional assignments are not automatically health
problems.

## Example

A floor may contain multiple areas:

```text
Example floor
  |
  +-- Area A
  |
  +-- Area B
```

Entities from both areas belong to the example floor, while the
areas remain distinct.

## Reliability features

The project includes:

- automated pytest tests
- GitHub Actions CI
- bounded dependency versions
- reusable HTTP connection pooling
- URL-safe query parameter handling
- bounded history and logbook responses
- input validation
- normalized exceptions
- total WebSocket operation timeouts
- protected WebSocket request IDs
- concurrent diagnostic queries
- regression coverage for installations with more than 500 entities
- registry response-shape validation
- registry slicing and count metadata tests
- topology override and hierarchy tests
- normalized cross-registry topology tests
- deterministic search sorting and filtering-before-slicing tests
- fixed read-only WebSocket command and MCP allowlist audits

## Environment configuration

The normal development installation uses:

```text
config/.env
```

Example:

```text
HA_URL=http://home-assistant:8123
HA_TOKEN=YOUR_LONG_LIVED_ACCESS_TOKEN
```

Never commit this file.

An alternative dotenv file may be selected with:

```text
HA_ENV_FILE=/path/to/file.env
```

Environment variables take precedence over dotenv values.

## Home Assistant access token

1. Sign in to Home Assistant with the account the MCP server will use.
2. Open that user's profile and security settings.
3. Create a long-lived access token.
4. Copy the token immediately; Home Assistant displays it only once.
5. Store it as `HA_TOKEN` in `config/.env` with the Home Assistant URL:

```text
HA_URL=http://home-assistant:8123
HA_TOKEN=YOUR_LONG_LIVED_ACCESS_TOKEN
```

### Token security

- A long-lived token inherits the permissions of its Home Assistant user.
- Home Assistant tokens are not narrowly scoped to individual API endpoints.
- Prefer a dedicated non-owner, non-administrator account if every required
  read operation works with that account.
- Restrict the credential file to its owner:

  ```bash
  chmod 600 config/.env
  ```

- Never commit the token or paste it into issues, logs, screenshots, or
  prompts.
- Revoke and replace the token immediately if it is exposed.

## Clean-clone installation

```bash
git clone git@github.com:gkalemis/homeassistant-mcp.git
cd homeassistant-mcp
```

Create a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install development dependencies:

```bash
python -m pip install -e ".[dev]"
```

For a runtime-only installation from the cloned source:

```bash
python -m pip install .
```

## Testing

Compile:

```bash
python -m compileall src tests
```

Run the test suite:

```bash
pytest -v
```

## Compatibility

- CI tests Python 3.11 through 3.14.
- The client targets modern Home Assistant REST and WebSocket APIs.
- Floor discovery requires a Home Assistant release with floor-registry
  support.
- Registry WebSocket APIs may evolve between Home Assistant releases.
- CI uses mocked Home Assistant responses and cannot guarantee compatibility
  with every Home Assistant release or installation.
- `config/entity_registry/list_for_display` may omit disabled registry
  entities.
- The exposed MCP surface remains read-only: it provides no service calls,
  state changes, registry writes, reloads, restarts, or generic WebSocket
  command tool.

## Codex MCP configuration

Example:

```toml
[mcp_servers.homeassistant]
command = "/path/to/homeassistant-mcp/.venv/bin/ha-mcp"
enabled = true
```

## Current MCP topology capabilities

Codex can inspect:

- entity states
- entity registry
- device registry
- area registry
- floor registry
- entity-to-device relationships
- device-to-area relationships
- area-to-floor relationships
- direct and inherited area assignments
- automation history
- automation logbook
- Home Assistant configuration health
- config-entry/integration relationships
- semantic entity and device search
- compact bounded topology summaries
- relationship-aware entity, device, and area diagnostics
- relationship-aware bounded home health overview

Example queries:

```text
Find every entity in an area.

Search for unavailable camera entities on a floor.

Find devices from an integration in an area.

Give me a compact summary of the home's topology.
```

The high-level discovery and health tools are `search_entities`,
`search_devices`, `summarize_home_topology`, and `summarize_home_health`.
Every returned collection is limited to
1..500 items, is sorted before slicing, and includes `total_*` and
`returned_*` metadata. Filters are combined with AND semantics.

## MCP tools (26)

The complete exposed MCP surface is:

- `home_assistant_status`
- `home_assistant_websocket_status`
- `get_config`
- `check_configuration`
- `list_services`
- `get_states`
- `get_entity`
- `list_entities`
- `list_automations`
- `list_scripts`
- `get_history`
- `get_logbook`
- `diagnose_automation`
- `get_entity_registry`
- `get_device_registry`
- `get_area_registry`
- `get_floor_registry`
- `find_entities_by_area`
- `find_entities_by_floor`
- `search_entities`
- `search_devices`
- `summarize_home_topology`
- `diagnose_entity`
- `diagnose_device`
- `diagnose_area`
- `summarize_home_health`

These are fixed read-only operations. The MCP surface provides no generic
REST or WebSocket execution tool and no service or mutation capability.

```text
Find every entity on a floor,
including entities in all areas assigned to that floor.
```

## MCP response limits

Potentially large responses are bounded by default.

The maximum configurable result limit accepted by the MCP interface
is 500.

Limits are applied only after complete topology resolution so valid
matches are not silently omitted.

## Home Assistant configuration validation

The server can invoke:

```text
POST /api/config/core/check_config
```

This validates Home Assistant configuration without modifying it.

## WebSocket support

The WebSocket client provides authenticated read-only access to:

- entity registry
- device registry
- area registry
- floor registry
- connectivity checks

Diagnostics additionally use the fixed read-only command
`config/entity_registry/list`. It remains internal and is not exposed as a
generic WebSocket MCP tool.

## Known limitation

Existing topology discovery and search tools use Home Assistant's
`config/entity_registry/list_for_display` representation.

This is display-oriented and may omit disabled registry entities.
Therefore area and floor topology results currently describe the
enabled/display entity set rather than necessarily every registry
entry.

Relationship-aware diagnostics use the full entity registry internally and
are not subject to this display-registry scope limitation. Raw full-registry
content is never returned.

## Development policy

Write capabilities will not be introduced until the read-only
discovery, diagnostics, tests, and safety boundaries are sufficiently
mature.
