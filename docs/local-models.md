# Running locally with a language model

A local model can turn a request into a recipe or choose a scientific tool. WRF still integrates the equations. The model does not generate weather fields. Every operation below also has a manual route. Read the [installation guide](install.md) first. Activate your environment before running nwp.

## 1. Choose your connection

Start your own Chat Completions server. Use a model that can follow JSON instructions. Structured tool calling is necessary only for the local tool router. No weights ship with this project.

|Server or interface|How to connect|Evidence|
|---|---|---|
|Loopback Chat Completions|Set the local /v1 URL and exact served ID|A live server returned a correct two-grid proposal and selected the precipitation tool with correct arrays|
|[LM Studio](https://lmstudio.ai/docs/developer/openai-compat)|Open the local server panel. Copy its base URL and model ID.|Interface documented. Separate installations untested.|
|[vLLM](https://docs.vllm.ai/en/latest/serving/openai_compatible_server/)|Use the served model name and enable tool calling only if supported by its template.|Untested here|
|[llama.cpp](https://github.com/ggml-org/llama.cpp/tree/master/tools/server) and [Ollama](https://docs.ollama.com/openai)|Check the installed server's Chat Completions support and tool format.|Untested here|

Install the agent profile for the full walkthrough. During interactive setup you can enter a loopback endpoint and model for this session. For repeat use set variables in the same terminal where nwp will run. Choose your server's actual port.

Linux shell

```sh
export NWP_AI_BASE=http://127.0.0.1:8000/v1
export NWP_AI_MODEL=user-selected-model
```

Windows PowerShell

```powershell
$env:NWP_AI_BASE='http://127.0.0.1:8000/v1'
$env:NWP_AI_MODEL='user-selected-model'
```

If the service requires authentication supply NWP_AI_KEY in the process environment. Use a dedicated key for the chosen endpoint. No key is needed for a local server that accepts anonymous requests. Keep the server on loopback and verify that it does not forward requests. WSL networking may place Windows and Linux in different loopback environments. Run the model client beside the server or use a deliberately configured authenticated HTTPS service for remote proposals.

## 2. Try one tool

```sh
nwp local 'Verify rainfall arrays forecast [0,2,4,0] and observed [0,0,3,1] in millimetres at threshold 1 mm using verify_precipitation.'
nwp verify examples/rain.json
```

Both should report an RMSE near 1.225 mm and one hit, one miss and one false alarm. Compare the echoed arguments. The router sends the question and six local tool definitions to the model, accepts exactly one allowlisted call and invokes the tool over stdio. It prints the computed answer directly. No data files, job lists, network actions or solver tools are available to this router. If your model cannot select tools, try the JSON interface.

## 3. Create and review an experiment

```sh
nwp suggest 'Plan 6 hours from 2026-12-04T12Z at 38.5 N and 98 W with spacing 27000 and 9000 metres.'
nwp plan examples/nests.json
```

The first command requests the five essential fields and fills other settings with defaults. The example JSON has a different rank count. Confirm the sign of longitude, valid times, physics, processor count and spatial coverage. If your model writes prose, omits a field or alters a date, reject the proposal. A useful starting context window is 8k tokens for short tool calls. This is a heuristic. Longer schemas and histories need more room.

For a graphical review, launch `nwp start` and open **Domain planner → Draft with a local model**. Inspect **Advanced recipe**, validate the domain, review the namelists and save the recipe. You can instead fill out the form with no model configured.

## 4. Run with a human decision

In a configured Linux environment with matching inputs, choose either form.

```sh
nwp guide --ask 'Plan 6 hours from 2026-12-04T12Z at 38.5 N and 98 W with spacing 27000 and 9000 metres.' --inputs forcing/20261204T12Z
nwp guide --recipe examples/nests.json --inputs forcing/20261204T12Z
```

Omit --inputs to request a provider check and a separate, size-limited download decision. Neither form submits until you type RUN. Poll the returned ID. Use `nwp diagnose ID` if a stage fails. The diagnosis only matches common messages. Read local logs before changing any setting.

## 5. Delegate an exact recipe

Connect a trusted agent to [the MCP service](agents.md). Start with a read-only plan. To authorize execution, make an operator-controlled copy of the reviewed JSON, protect the inputs and configure the approval variables in the server environment. The agent can then submit that exact recipe once, inspect progress, extract a point forecast and request output maps. This route does not grant a shell. The authority is only as strong as local file permissions. Disable any unrelated tools that can write to the operator's configuration.

## 6. Work without a model

Unset the model variables or open another terminal. Run `nwp start`, `nwp plan`, `nwp guide --recipe`, `nwp run` or the analysis commands directly. Cloud access is never required. A remote proposal shares your text with a separate operator and can incur charges. See [remote use](agents.md) before enabling it.
