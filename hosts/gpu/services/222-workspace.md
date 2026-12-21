# CT 222 · Workspace

| Service | Bind | Version or purpose |
| --- | --- | --- |
| `open-webui.service` | `192.168.2.222:8080` | Open WebUI 0.14.2 |
| `open-terminal.service` | `127.0.0.1:8000` | Open Terminal 0.19.4 via the authenticated Open WebUI proxy |
| `searxng.service` | `127.0.0.1:8888` | Local search aggregator with HTML and JSON enabled |

All three services are enabled. Open WebUI and Open Terminal use separate Python 3.12 environments in `/opt/workspace/webui` and `/opt/workspace/terminal`. The workspace directory is `/srv/workspace`; the **Projetos** folder uses `/srv/workspace/projetos`. Open WebUI application data and its SQLite database live under `/var/lib/open-webui`. Private environment files live under `/etc/workspace/`.

## Integrations

- **Chat.** The Qwen4 model is served by [CT 221](221-strata.md). See the [allowlisted settings export](../snapshots/open-webui/settings.json) for model metadata and registered connection options. Workspace model access and permissions are managed in Open WebUI. Machine access and model access are separate.
- **Media.** The OpenAI-compatible image connection `flux3-lxc223` supports generation and editing via [CT 223](223-media.md). ACE-Step and Chatterbox tools attach private audio files to the chat. The native read-aloud provider uses Chatterbox in CPU mode and returns MP3.
- **Web search.** The Open WebUI backend calls SearXNG over loopback. SearXNG aggregates upstream engines, so queries sent to enabled public upstreams leave the LXC. The local search endpoint does not expose the Strata API. See `/etc/searxng/settings.yml` for enabled engines and the settings export for WebUI defaults.
- **Pangolin.** The user's proxy fronts Open WebUI. Keep its hostname, access policy, and any proxy or header credentials in the inventory of the host or service that runs it. The public route and an authentication bypass were not verified in this capture.

## Open Terminal and file access

Machine `workspace-222` is configured as a Bearer-authenticated connection. Its **Open WebUI Access** option is enabled. An authorized process gets a scoped `OPEN_WEBUI_URL` and `OPEN_WEBUI_TOKEN` through the local tunnel. The variables should be checked for presence without printing their values. A fresh terminal gets its environment at creation. Use `owui files get <file-id>` to retrieve a file the current user can access.

```sh
test -n "$OPEN_WEBUI_URL" && test -n "$OPEN_WEBUI_TOKEN" && command -v owui
```

The check belongs in an Open WebUI-started command or terminal. A direct SSH shell does not inherit the chat tunnel. The file download was verified by comparing SHA-256 with the stored test file.

## Local terminal patch

The Qwen/Strata API emitted `manage_terminal` calls without an Enter character even when prompted to include one. The installed adapter in Open WebUI adds a boolean `submit` for `method: "update"`. It sends Enter after `input`, or sends Enter alone if `input` is omitted. Calls without `submit` continue to type literal input.

```json
{"method": "update", "input": "echo teste", "submit": true}
```

Use a fresh terminal if its prompt has leftover concatenated commands. For non-interactive jobs, `run_command` runs the command directly.

The local change is in `/opt/workspace/webui/lib/python3.12/site-packages/open_webui/utils/tools.py`. The original was saved beside it as `tools.py.before-terminal-submit`. The previous standalone Enter tool was removed. The [native patch](../snapshots/open-webui/manage-terminal-submit.patch) and [agent-instruction unit drop-in](../snapshots/systemd/open-terminal.20-workspace-terminal-instructions.conf) are kept separately for upgrade review.

[Open Terminal connection documentation](https://docs.openwebui.com/features/open-terminal/setup/connecting/) · [Open WebUI audio settings](https://docs.openwebui.com/features/voice/text-to-speech/)
