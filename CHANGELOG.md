# Changelog

All notable changes to this project will be documented here.

## [0.5.0]

### Added

- Automated pytest test suite
- GitHub Actions CI
- Custom Home Assistant MCP exception hierarchy
- Entity ID validation
- Domain validation
- ISO-8601 timestamp validation
- Result limit validation
- Optional end times for history and logbook requests
- Configurable bounded response sizes
- Async context-manager support for HomeAssistantClient

### Changed

- Dependencies now use bounded compatible version ranges
- REST requests reuse one httpx AsyncClient
- History and logbook query strings now use httpx query parameters
- Automation diagnostics execute independent REST calls concurrently
- WebSocket request IDs are generated internally
- WebSocket caller-provided IDs cannot override generated IDs
- WebSocket timeout now applies to the entire operation
- REST, authentication and WebSocket failures use normalized errors
- Large MCP responses are bounded by default
- Configuration loading no longer loads dotenv at module import time

### Removed

- Generated egg-info metadata from source control

### Safety

- No service execution
- No entity modification
- No automation modification
- No script modification
- No restart operations

## [0.4.0]

### Added

- Home Assistant WebSocket API client
- WebSocket authentication
- Generic WebSocket command infrastructure
- Read-only WebSocket connectivity check
- Full Home Assistant configuration validation

### Known limitations

- Automation component validation is not exposed because the
  documented validate_config WebSocket behavior did not match the
  Home Assistant 2026.8 instance used during development.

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
