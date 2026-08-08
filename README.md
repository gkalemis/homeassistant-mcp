# Codex Home Assistant MCP

A read-only MCP server that allows Codex and other MCP-compatible
clients to inspect, diagnose, and understand a Home Assistant
installation.

## Current version

0.6.0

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
- Resolve direct entity area assignments
- Resolve area assignments inherited from devices
- Preserve entity-level area overrides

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

Version 0.6.0 remains operationally read-only.

It cannot:

- turn devices on or off
- call Home Assistant services
- modify entity states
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
  +---------- Entity Registry
  |
  +---------- Device Registry
  |
  +---------- Area Registry
```

## Topology resolution

Home Assistant entities can obtain their area in two ways.

An entity may have a direct area assignment:

```text
Entity
  |
  +--> Area
```

Or an entity may inherit its area from its device:

```text
Entity
  |
  +--> Device
         |
         +--> Area
```

If an entity has its own explicit area assignment, that assignment
takes precedence over the device area.

The `find_entities_by_area` MCP tool implements this resolution.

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

## Current MCP discovery capabilities

Codex can inspect:

- current entity states
- entity registry
- device registry
- area registry
- entity/device/area relationships
- automation history
- automation logbook
- Home Assistant configuration health

This allows queries such as:

```text
Find every entity in the Basement, including entities
that inherit their area from a device.
```

## MCP response limits

Potentially large responses are bounded by default.

History and logbook tools support:

- `start_time`
- optional `end_time`
- configurable `limit`

The maximum result limit accepted by the MCP interface is 500.

## Home Assistant configuration validation

The server can invoke:

```text
POST /api/config/core/check_config
```

This validates Home Assistant configuration without modifying it.

## WebSocket support

The WebSocket client provides authenticated access to read-only
Home Assistant registry information and connectivity checks.

## Development policy

Write capabilities will not be introduced until the read-only
discovery, diagnostics, tests, and safety boundaries are sufficiently
mature.
