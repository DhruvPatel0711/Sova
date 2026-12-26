"""One tool definition, called over stdio and over Streamable HTTP on loopback."""
import asyncio, json, socket, subprocess, sys, time
from mcp.server.mcpserver import MCPServer

server = MCPServer("sova-experiment")

@server.tool()
def add(a: int, b: int) -> int:
    """Add two integers."""
    return a + b

async def use(client):
    async with client:
        tools = [t.name for t in (await client.list_tools()).tools]
        good = await client.call_tool("add", {"a": 2, "b": 3})
        bad = await client.call_tool("add", {"a": "x", "b": 3})
        return dict(tools=tools, result=good.content[0].text, bad_input_rejected=bool(bad.is_error))

async def main():
    from mcp import Client, StdioServerParameters
    from mcp.client.stdio import stdio_client
    out = {}
    t = time.perf_counter()
    out["stdio"] = await use(Client(stdio_client(StdioServerParameters(command=sys.executable, args=[__file__, "stdio"]))))
    out["stdio"]["seconds"] = round(time.perf_counter() - t, 1)
    with socket.socket() as s: s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]
    p = subprocess.Popen([sys.executable, __file__, "http", str(port)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(100):
            try: socket.create_connection(("127.0.0.1", port), .2).close(); break
            except OSError: await asyncio.sleep(.1)
        out["streamable_http"] = await use(Client(f"http://127.0.0.1:{port}/mcp"))
    finally: p.kill()
    print(json.dumps(out, indent=1))

if __name__ == "__main__":
    if sys.argv[1:] == ["stdio"]: server.run("stdio")
    elif sys.argv[1:2] == ["http"]: server.run("streamable-http", host="127.0.0.1", port=int(sys.argv[2]))
    else: asyncio.run(asyncio.wait_for(main(), 50))
