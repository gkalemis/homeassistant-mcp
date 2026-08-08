# Codex Home Assistant MCP

A read-only MCP server that allows Codex and other MCP-compatible
clients to inspect and diagnose a Home Assistant installation.

## Current version

0.4.0

## Features

### Connectivity

- Check Home Assistant REST API connectivity
- Check authenticated WebSocket API connectivity

### Entities

- List all entities
- List entities by domain
- Inspect a specific entity

### Automations

- List automation entities
- Inspect automation state
- Inspect automation history
- Inspect automation logbook
- Run combined automation diagnostics

### Scripts

- List Home Assistant script entities

### Configuration

- Read Home Assistant configuration information
- Run the full Home Assistant configuration check

### Services

- List registered Home Assistant services
- Services cannot currently be executed

## REST and WebSocket APIs

The MCP server communicates with Home Assistant using both APIs:

```text
Codex
  |
  | MCP / stdio
  |
ha-mcp
  |
  +---------------- REST API
  |
  +---------------- WebSocket API
  |
Home Assistant
```

The WebSocket layer is currently used only for authenticated
connectivity checks and provides infrastructure for future features.

## Safety

Version 0.4.0 is operationally read-only.

It cannot:

- turn devices on or off
- execute Home Assistant services
- modify entity states
- modify automations
- modify scripts
- modify dashboards
- restart Home Assistant

Configuration checking and diagnostic operations do not modify
Home Assistant.

## Environment configuration

Create:

```text
config/.env
```

Example:

```text
HA_URL=http://home-assistant:8123
HA_TOKEN=YOUR_LONG_LIVED_ACCESS_TOKEN
```

Never commit this file.

## Installation

Create a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install the project:

```bash
pip install -e .
```

## Codex MCP configuration

Example:

```toml
[mcp_servers.homeassistant]
command = "/path/to/codex-homeassistant/.venv/bin/ha-mcp"
enabled = true
```

## Development

Compile check:

```bash
python -m compileall src
```

Run manually:

```bash
ha-mcp
```

The server uses stdio transport. When started manually it waits
for an MCP client connection.

## Home Assistant configuration validation

The server can run Home Assistant's full configuration check through:

```text
POST /api/config/core/check_config
```

No configuration is changed by this operation.

## Automation validation

Home Assistant documents a WebSocket `validate_config` command for
validating triggers, conditions and actions.

This MCP server does not currently expose that command because the
Home Assistant 2026.8 instance used during development rejects those
payload fields despite the published API documentation.

The feature will remain disabled until its behavior is verified against
the running Home Assistant API rather than guessed from undocumented
implementation details.
