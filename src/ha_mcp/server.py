from mcp.server import MCPServer

from .client import HomeAssistantClient
from .config import load_settings
from .tools import register_tools


def create_server() -> MCPServer:
    settings = load_settings()

    client = HomeAssistantClient(settings)

    mcp = MCPServer("Home Assistant")

    register_tools(mcp, client)

    return mcp


def main() -> None:
    mcp = create_server()
    mcp.run()


if __name__ == "__main__":
    main()
