# Changelog

All notable changes to this project will be documented here.

## [0.4.0]

### Added

- Home Assistant WebSocket API client
- WebSocket authentication
- Generic WebSocket command infrastructure
- Read-only WebSocket connectivity check
- Full Home Assistant configuration validation

### Changed

- Home Assistant client now supports both REST and WebSocket APIs
- Added the `websockets` Python dependency

### Known limitations

- The documented Home Assistant `validate_config` WebSocket command
  rejects trigger, condition and action payloads on the Home Assistant
  2026.8 instance used during development.
- Automation component validation is therefore not exposed as an MCP
  tool until the API behavior is verified.

### Safety

- No service execution
- No entity modification
- No automation modification
- No script modification
- No Home Assistant restart operations

## [0.3.0]

### Added

- Combined automation diagnostics
- Automation state inspection
- Automation history
- Automation logbook information

## [0.2.0]

### Added

- Home Assistant configuration information
- Entity history
- Logbook support
- Service discovery

## [0.1.0]

### Added

- Initial MCP server
- Home Assistant API connectivity
- Entity listing
- Entity inspection
- Automation listing
- Script listing
