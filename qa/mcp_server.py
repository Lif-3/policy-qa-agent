"""MCP server: lets Claude Desktop, Claude Code or any MCP client search and
ask the company policies as tools.

    python -m qa.mcp_server            # stdio, for Claude Desktop / Claude Code
"""
from mcp.server.mcpserver import MCPServer

from .answer import get_answerer

server = MCPServer(
    name="policy-qa",
    instructions="Company policy lookup. Use ask_policy for a direct answer with citations, "
    "or search_policies to read the matching sections yourself.",
)
_answerer = get_answerer()


@server.tool()
def search_policies(query: str, k: int = 5) -> list[dict]:
    """Return the policy sections that best match the query, with their ids and text."""
    return [{"id": c.id, "doc": c.doc, "section": c.section, "score": s, "text": c.text}
            for c, s in _answerer.index.search(query, max(1, min(k, 10)))]


@server.tool()
def ask_policy(question: str) -> dict:
    """Answer a policy question using only the policy documents. Returns the answer,
    its citations, or who to ask when the policies don't cover it."""
    return _answerer.ask(question).model_dump()


if __name__ == "__main__":
    server.run("stdio")
