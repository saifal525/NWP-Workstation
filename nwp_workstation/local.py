"""Single-turn, loopback-only routing to a narrow set of MCP tools."""

import asyncio, json, os, sys, urllib.request
from urllib.parse import urlsplit
from .assistant import NoRedirect

ALLOWED = {
    "nwp_workspace_plan",
    "nwp_open_run",
    "nwp_run_metadata",
    "nwp_run_advice",
    "plan_wrf",
    "fit_domain",
    "domain_outline",
    "verify_precipitation",
    "list_capabilities",
    "generate_namelists",
}


async def route(question):
    from mcp import Client, StdioServerParameters

    base = os.environ.get("NWP_AI_BASE", "http://127.0.0.1:8000/v1").rstrip("/")
    u = urlsplit(base)
    if (
        u.hostname not in ("127.0.0.1", "::1")
        or u.scheme not in ("http", "https")
        or u.username
        or u.password
        or u.query
        or u.fragment
    ):
        raise ValueError("Only local model endpoints allowed")
    if not 1 <= len(question) <= 4000:
        raise ValueError("Specify a short question")
    async with Client(
        StdioServerParameters(
            command=sys.executable, args=["-m", "nwp_workstation.cli", "mcp"]
        )
    ) as client:
        catalog = await client.list_tools()
        tools = [
            {
                "type": "function",
                "function": {
                    "name": t.name,
                    "description": t.description,
                    "parameters": t.input_schema,
                },
            }
            for t in catalog.tools
            if t.name in ALLOWED
        ]
        messages = [
            dict(
                role="system",
                content="Select exactly one tool. Never guess coordinates or dates. Use metres for spacing, UTC YYYY-MM-DDTHHZ for cycles and millimetres for rain. Supply only the requested inputs.",
            ),
            dict(role="user", content=question),
        ]
        body = dict(
            model=os.environ["NWP_AI_MODEL"],
            temperature=0.1,
            messages=messages,
            tools=tools,
            tool_choice="auto",
        )
        headers = {"Content-Type": "application/json"}
        if os.getenv("NWP_AI_KEY"):
            headers["Authorization"] = "Bearer " + os.environ["NWP_AI_KEY"]

        def request():
            req = urllib.request.Request(
                base + "/chat/completions", json.dumps(body).encode(), headers
            )
            with urllib.request.build_opener(
                urllib.request.ProxyHandler({}), NoRedirect()
            ).open(req, timeout=90) as resp:
                return json.loads(resp.read(65536))["choices"][0]["message"].get(
                    "tool_calls", []
                )

        calls = await asyncio.to_thread(request)
        if len(calls) != 1:
            raise ValueError(
                "Expected one structured tool call. Use the manual CLI if unsupported."
            )
        f = calls[0]["function"]
        if f["name"] not in ALLOWED:
            raise ValueError("Unapproved tool")
        args = json.loads(f["arguments"])
        if not isinstance(args, dict):
            raise ValueError("Invalid arguments")
        result = await client.call_tool(f["name"], args)
        if result.is_error:
            raise ValueError(
                "Tool rejected the model proposal. Verify parameters manually."
            )
        value = result.structured_content
        if value is None:
            value = json.loads(result.content[0].text)
        return dict(tool=f["name"], arguments=args, result=value)
