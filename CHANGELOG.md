# Changelog

All notable changes to this project will be documented here.

## [0.6.0]

### Added

- Home Assistant entity registry discovery
- Home Assistant device registry discovery
- Home Assistant area registry discovery
- Entity-to-device relationship discovery
- Device-to-area relationship discovery
- `find_entities_by_area` MCP tool
- Direct entity-area assignment resolution
- Device-inherited area resolution
- Entity-level area override handling
- Tests for direct and inherited area relationships

### Verified

- Entity, device, and area registry access
- Area lookup and effective-area resolution
- Direct and inherited area assignment behavior
- Read-only registry and topology operations

### Safety

- All new registry operations are read-only
- No Home Assistant service execution
- No entity modification
- No registry modification
- No automation modification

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
- Regression tests for filtering installations with more than 500 entities

### Changed

- Dependencies use bounded compatible version ranges
- REST requests reuse one httpx AsyncClient
- History and logbook queries use httpx query parameters
- Automation diagnostics execute independent REST calls concurrently
- WebSocket request IDs are generated internally
- WebSocket caller-provided IDs cannot override generated IDs
- WebSocket timeout applies to the entire operation
- REST, authentication and WebSocket failures use normalized errors
- Large MCP responses are bounded by default
- Configuration loading no longer loads dotenv at module import time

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
  Home Assistant instance used during development.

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
