# Codex Home Assistant MCP

A read-only MCP server that allows Codex and other MCP-compatible
clients to inspect, diagnose, and understand a Home Assistant
installation.

## Current version

0.7.0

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

### Devices

- Read the Home Assistant device registry
- Resolve entity-to-device relationships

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

## Safety

Version 0.7.0 remains operationally read-only.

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

## Example

A floor may contain multiple areas:

```text
Basement floor
  |
  +-- Basement area
  |
  +-- Room 1 area
```

Entities from both areas belong to the Basement floor, while the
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

## Installation

Create a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install development dependencies:

```bash
pip install -e ".[dev]"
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

## Codex MCP configuration

Example:

```toml
[mcp_servers.homeassistant]
command = "/path/to/codex-homeassistant/.venv/bin/ha-mcp"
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

Example queries:

```text
Find every entity in the Basement area.
```

```text
Find every entity on the Basement floor,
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

## Known limitation

Topology discovery currently uses Home Assistant's
`config/entity_registry/list_for_display` representation.

This is display-oriented and may omit disabled registry entities.
Therefore area and floor topology results currently describe the
enabled/display entity set rather than necessarily every registry
entry.

## Development policy

Write capabilities will not be introduced until the read-only
discovery, diagnostics, tests, and safety boundaries are sufficiently
mature.
