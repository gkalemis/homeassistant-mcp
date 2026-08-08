# Codex Home Assistant MCP

A read-only MCP server that allows Codex and other MCP-compatible
clients to inspect and diagnose a Home Assistant installation.

## Current version

0.5.0

## Features

### Connectivity

- REST API health check
- Authenticated WebSocket health check

### Entities

- List entity states
- List entities by domain
- Inspect a specific entity
- Bounded MCP responses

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
- Service execution is disabled

## Safety

Version 0.5.0 remains operationally read-only.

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
```

## Reliability features

Version 0.5.0 adds:

- automated tests
- GitHub Actions CI
- bounded dependency versions
- reusable HTTP connection pooling
- URL-safe query parameter handling
- bounded history and logbook responses
- input validation
- normalized exceptions
- total WebSocket operation timeouts
- protected WebSocket request IDs
- concurrent automation diagnostics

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

Normal environment variables take precedence over dotenv values.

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
python -m compileall src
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

This checks the Home Assistant configuration but does not modify it.

## WebSocket support

The WebSocket client currently provides authenticated connectivity
checking with Home Assistant's ping/pong mechanism.

The infrastructure is intentionally kept read-only in version 0.5.0.

## Development policy

Write capabilities should not be added until the read-only client,
tests, error handling and safety boundaries are considered stable.
