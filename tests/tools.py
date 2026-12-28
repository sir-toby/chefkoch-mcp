from fastmcp import Client
from fastmcp.client.client import CallToolResult
from mcp.types import TextContent

from chefkoch_mcp import server


async def call(tool: str, **args: object) -> CallToolResult:
    async with Client(server.build()) as c:
        result: CallToolResult = await c.call_tool(tool, args)
        return result


def text(result: CallToolResult) -> str:
    content = result.content[0]
    assert isinstance(content, TextContent)
    return content.text


def structured(result: CallToolResult) -> dict[str, object]:
    assert result.structured_content is not None
    return result.structured_content
