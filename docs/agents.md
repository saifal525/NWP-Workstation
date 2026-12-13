# Optional agents

Use `nwp mcp` as a local stdio subprocess with the agent extra installed. The [MCP Python SDK](https://py.sdk.modelcontextprotocol.io/v2/migration/) supplies protocol handling and schemas. No HTTP MCP server. The SDK client was used to exercise local tool calls. Individual external clients remain untested.

|Tool|Example JSON arguments|Result|
|---|---|---|
|plan_wrf|{"config":{"lat":38.5,"lon":-98,"spacing":[27000,9000],"start":"2026-12-04T12Z"}}|Dry run, approximate budgets, forcing names|
|nwp_workspace_plan|Same config|Local GFS gaps, resource estimates and solver issues|
|nwp_run_metadata|job_id|Saved recipe and current state|
|nwp_run_advice|job_id|Status, diagnostic hints or available domains|
|nwp_open_run|job_id|History names and domain links relative to the local browser server|
|domain_outline|Same config|Approximate geographic polygons in degrees|
|verify_precipitation|{"samples":{"forecast":[1,2],"observed":[0,2],"threshold":1}}|Paired mm scores|
|get_system_capabilities|{}|Host and tool indicators|
|job_status|{"job_id":"00000000000000000000000000000000"}|Progress for a real local ID only|
|list_capabilities, list_jobs|{}|Products and units, or recent jobs|
|fit_domain|config plus west, south, east, north in degrees|Outer grid proposal|
|generate_namelists|Same config|Review-only text with placeholder geography path|
|diagnose_wrf_failure, experiment_report|job_id|Stage hints or recipe and elapsed time|
|compare_experiments|first_id and second_id|Configuration differences|
|generate_weather_map|job_id, index, product, domain|Writes a uniquely named PNG in the experiment|
|extract_point_forecast|job_id, lat, lon, product, domain|Nearest series and distances|
|atmospheric_profile|job_id, lat, lon, index, domain|WRF mass levels|
|compare_rain|left and right job IDs, valid UTC as YYYY-MM-DD_HH:MM:SS, hours, domain|Matched rainfall differences|
|list_weather_products|job_id, domain|Field IDs, missing inputs and units|
|inspect_forecast_location|job_id, index, product, lat, lon, domain|A grid sample, forecast time and diagnostic method|
|generate_point_chart|job_id, index, lat, lon, domain, kind|Save meteogram, time-section or tephigram|

The last seven require viewer dependencies. For a full [forecast desk](products.md), install the agent profile. The default server has no solver or network authority. It can produce new local plot files. Setting NWP_ONLINE=1 before launch adds check_gfs with config and optional latest flag. This contacts NOAA's public object storage. Model clients can see returned data, including job locations and recipes, so use local-only clients for sensitive studies. Domain numbers start at 1, frame indices at 0.

Use the active virtual environment's absolute nwp executable if the client cannot inherit PATH. For [Hermes](https://hermesagent.com/docs/user-guide/features/mcp) merge this entry into a user-selected profile, preserving other entries.

```yaml
mcp_servers:
  weather:
    command: nwp
    args: ["mcp"]
```

[OpenCode](https://opencode.ai/docs/mcp-servers/) uses a local command array. Example fragment

```json
{"mcp":{"weather":{"type":"local","command":["nwp","mcp"],"enabled":true}}}
```

For [Codex](https://developers.openai.com/codex/mcp/) and [Claude Code](https://code.claude.com/docs/en/mcp) select stdio with command nwp and argument mcp. Check the client's trust and transmission policies. OpenClaw is unverified. Set NWP_EXPERIMENTS consistently in processes sharing job IDs.

## Optional execution on Linux

The operator can set NWP_APPROVED_RECIPE to an absolute path to an operator-controlled JSON recipe and NWP_INPUTS to an absolute GFS cycle directory. Use a private, stable NWP_EXPERIMENTS directory. Keep those files and the server environment outside agent write access. Set the WRF installation paths and resource policy first. Restart the chosen server after configuring the environment. The default MCP server exposes no execution tool. The desktop launcher has a separate session key and ten-minute, single-use forecast review.

This enables run_approved_wrf with the same config as plan_wrf and cancel_approved_wrf with a job_id. Alternatively POST the recipe itself as JSON to /jobs. An exact match after default expansion can spend the authorization once per experiment root, even on failure. Check the resulting job ID with job_status or GET /jobs/{key}. A different root creates a different authorization scope. Unset both variables and stop the service after use. Anyone able to access the enabled server can spend the approval. This is for trusted single-user hosts only. For automatic GFS retrieval instead of pre-staged inputs, leave NWP_INPUTS unset and supply NWP_APPROVED_DOWNLOAD_MIB as a positive integer within the installation limit. This authorizes NOAA checks and a bounded download for the exact recipe. A failed review consumes the authorization. No approval can be created through MCP.

## NWP Beast workflow

Use nwp_workspace_plan, plan_wrf, domain_outline and generate_namelists for review. With operator approval use run_approved_wrf once, then job_status and nwp_run_advice. For a completed job, open the domain link from nwp_open_run on the same workstation, or call list_weather_products and generate_weather_map. Domain numbers start at one and frame indices at zero. Inspect a cell with inspect_forecast_location or plot a time series with generate_point_chart. These portable operations cover the public WRF/GFS workflow. They exclude private integrations, remote machine control, ICON and other data providers.

## Chat Completions proposals

The independent `nwp suggest` adapter sends the supplied text, generation settings and a fixed format instruction. A server must accept the Chat Completions messages and temperature fields and return one JSON object in message content. No tool calling required. Allocate sufficient context for the request and a short JSON response. No measured minimum. [LM Studio](https://lmstudio.ai/docs/developer/openai-compat) and similar local implementations are candidates. Ollama, llama.cpp, vLLM and hosted providers are untested.

```sh
export NWP_AI_BASE=http://127.0.0.1:8000/v1
export NWP_AI_MODEL=user-selected-model
nwp suggest 'Plan 6 hours from 2026-12-04T12Z at 38.5 N 98 W with spacing 27000 and 9000 metres'
```

A separately hosted endpoint requires HTTPS and `--allow-remote` on each request. For example, an operator may set NWP_AI_BASE to https://api.openai.com/v1 and supply NWP_AI_KEY via a secret manager. Confirm the endpoint, costs and [provider contract](https://platform.openai.com/docs/api-reference/chat/create) first. Never put keys in prompts. Credentials are sent to the configured endpoint. Remote use shares the entire question, including any coordinates in it. No file attachment, tool execution or automatic retry. A local provider might proxy requests elsewhere. A model can return valid yet unintended settings. Only reviewed recipes should be used.
