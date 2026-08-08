class HomeAssistantMCPError(Exception):
    """Base exception for Home Assistant MCP errors."""


class HomeAssistantConnectionError(HomeAssistantMCPError):
    """Raised when Home Assistant cannot be reached."""


class HomeAssistantAPIError(HomeAssistantMCPError):
    """Raised when Home Assistant returns an API error."""


class HomeAssistantAuthenticationError(HomeAssistantMCPError):
    """Raised when Home Assistant authentication fails."""


class HomeAssistantValidationError(HomeAssistantMCPError):
    """Raised when local input validation fails."""
