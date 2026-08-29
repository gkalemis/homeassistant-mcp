# Changelog

All notable changes to this project will be documented here.

## [0.10.1]

### Fixed

- Affected area, floor, and domain health observations now use the same
  canonical entity-health classification as the main health summary
- Disabled registry entities without runtime state are consistently
  classified as disabled rather than `no_state`
- Enabled registry entities without runtime state remain `no_state`;
  runtime-only and `unknown`-state semantics are unchanged
- Device-health aggregation and finding-suppression behavior are unchanged
- The public response shape is unchanged

### Safety

- No MCP tools or Home Assistant API commands were added
- The MCP surface remains strictly read-only

## [0.10.0]

### Added

- `summarize_home_health` for a compact relationship-aware health overview
- Global scope with optional AND-combined area, floor, and domain filters
- Scoped device-health aggregation using effective entity-area and floor
  relationships
- Deterministic finding deduplication and device-level suppression of
  redundant child findings
- Bounded affected area, floor, and domain summaries with exact total and
  returned counts
- Conservative `healthy`, `attention`, and `indeterminate` health-status
  semantics
- Partial-source handling that separates diagnostic completeness from
  materially indeterminate health
- Privacy-conscious projections that exclude raw state, registry, and
  config-entry payloads

### Changed

- No changes to existing v0.8 or v0.9 public tool contracts
- No new Home Assistant REST or WebSocket command is required

### Safety

- The MCP surface remains strictly read-only
- No service execution, state or registry mutation, automation editing,
  reload, or restart capability
- No generic REST or WebSocket execution tool
- Findings describe observed conditions without claiming root causes

## [0.9.0]

### Added

- `diagnose_entity` for normalized state, registry, device, effective-area,
  floor, sibling, and issue context
- `diagnose_device` for related entities, aggregate health, domains,
  integrations, and relationship findings
- `diagnose_area` for direct devices, effective-area entities, domains,
  floor context, and relationship findings
- Full entity-registry visibility for diagnostics through the fixed
  read-only `config/entity_registry/list` command
- Partial-source diagnostics with normalized completeness metadata and
  dependent-finding suppression
- Shared relationship-aware `DiagnosticContext` with deterministic,
  bounded projections and conservative issue handling

### Changed

- Diagnostics use the `full_registry_and_current_states` entity scope
- Existing v0.8 discovery and search tools retain their previous
  `list_for_display` scope and behavior
- Existing v0.8 public tool contracts remain unchanged

### Safety

- Diagnostics remain strictly read-only
- No service execution or entity-state changes
- No registry, automation, or script mutation
- No reload or restart operations
- No generic REST or WebSocket execution tool
- Raw registry and config-entry payloads are never returned

### Known limitations

- Some diagnostic conditions may not exist in every Home Assistant
  installation
- Partial-source failure paths are primarily validated with synthetic tests
- Home Assistant registry APIs may evolve between releases
- Disabled, device-less, area-less, floor-less, and runtime-only conditions
  are not automatically faults

## [0.8.0]

### Added

- Dedicated normalized `TopologySnapshot` discovery layer
- Fixed read-only `config_entries/get` client method
- `search_entities` with name/ID, domain, device, area, floor,
  integration, state, and availability filters
- `search_devices` with name/ID, area, floor, integration, and
  associated-entity availability filters
- `summarize_home_topology` with bounded floors, areas, devices,
  integrations, domains, and entity availability counts
- Compact discovery responses that omit raw attributes, identifiers,
  connections, configuration URLs, and credentials
- `enabled_registry_and_current_states` scope metadata
- Dedicated topology, deterministic ordering, filtering-before-slicing,
  response-count, command-audit, and tool-allowlist tests

### Changed

- Area and floor entity discovery now share the topology layer
- Entity area overrides continue to take precedence over device areas
- Floor resolution derives from each entity's effective area
- Current-state-only entities are included in semantic search
- Registry entities without state are reported as `no_state`
- Only the exact `unavailable` state is considered unavailable

### Safety

- No generic WebSocket MCP tool
- No service execution or entity-state changes
- No registry, automation, script, reload, restart, or other write tools

## [0.7.0]

### Added

- Home Assistant floor registry discovery
- `get_floor_registry` MCP tool
- `find_entities_by_floor` MCP tool
- Area-to-floor relationship resolution
- Multi-area floor topology support
- Shared effective entity-area resolver
- Floor hierarchy tests
- Registry response-shape tests
- Registry slicing and count-metadata tests
- Over-limit area topology tests

### Changed

- `find_entities_by_area` now uses the shared effective-area resolver
- Direct entity-area assignments consistently override device-area inheritance
- Floor limits are applied after complete topology resolution

### Verified

- Floor registry access and multi-area floor resolution
- Direct and device-inherited area assignments
- Entity-level area overrides across floor boundaries
- Complete topology resolution before result limiting
- Read-only floor and area lookup behavior

### Known limitation

- Entity topology uses Home Assistant's display-oriented entity registry
  response and may omit disabled entities.

### Safety

- No registry mutation
- No service execution
- No entity modification
- No automation modification
- No Home Assistant restart operations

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
