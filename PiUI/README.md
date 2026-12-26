# Grap:Ht3r

Grap:Ht3r is an early local-only UI for Pi sessions using the configured Bonsai 2 MLX provider.

**2026-12-11:** Bonsai 2.5 27B MLX (127.0.0.1:8142, `~/Desktop/Void/Bonsai25/server.sh`) and MiniCPM5 15B-A2.5B (mlx-vlm, 127.0.0.1:8141, `~/Desktop/Void/MiniCPM5/server.sh`) are extra choices, read-only only; see WORKLOG.md.

**2026-11-15:** the default model is now LFM3-1.7B (llama.cpp, 127.0.0.1:8082, started from the UI with `LFM3/server_agent.sh`). Its read-only runs add `wiki_search`, `web_search` and `web_fetch` (needs `zsh ~/Desktop/Void/LFM3/search/search.sh start` for the web tools) and the LFM3 guard extension. Bonsai 2 stays selectable in the model menu with its original behavior; P1 fixture runs are Bonsai 2 only. See WORKLOG.md and SECURITY.md (2026-11-15).

## Start

Launcher (2026-11-16): double-click `~/Desktop/PiUI.command` (it runs `~/Desktop/Void/scripts/piui.command`). It starts the Mac search stack if needed, starts this host (or reuses a running one), and opens the page; closing its Terminal window stops the host it started. The LFM3 server is still started from the page.

Or run the Studio host by hand:

```sh
node /Users/YOU/Desktop/Void/PiUI/server.mjs
```

Open the loopback URL printed by the host. The default UI port is `4173`; `PORT` can select another available port. In the UI, use **サーバーを起動** when Bonsai 2 is stopped. The button only runs the fixed `Bonsai2/scripts/start_mlx_server.sh` configuration for Bonsai 2 27B on loopback port 8081; it does not accept commands or paths. A matching server already on 8081 is reused, and a different model prevents startup. A server started by this host is stopped when the Studio host exits.

## Current behavior

- Runs Pi RPC with `read`, `grep`, `find`, and `ls` tools only. Bash, write tools, MCP, extensions, and skills are disabled.
- Shows the provider/model identity returned by Pi's session state and warns when it differs from configured identity.
- Shows model-server readiness and starts the fixed Bonsai 2 27B MLX server on manual request. Pi connection remains disabled until the configured model ID is reachable.
- Applies system-wide memory preflight checks in both the UI and API: cold start requires at least 13.5 GiB and 70% `memory_pressure` free; read-only work requires 7.5 GiB and P1 fixture work 12.5 GiB. The common MLX launcher applies the same cold-start condition to Bonsai 2 27B outside PiUI. These are provisional thresholds from recorded runs, not process-memory measurements or safety guarantees. Active runs are not killed automatically; warnings explain the manual stop sequence.
- Streams assistant text and tool events; `agent_settled` determines completion, while abort acknowledgement alone does not.
- Writes run metadata, Pi session files, conversation input, RPC events, stderr, and memory samples under `bonsai/runs/<run_id>/`.
- Lists saved runs in the UI and can display their recorded user/assistant text and tool names. Only read-only Pi sessions with a matching session file and still-existing original workspace can be resumed; resume copies the Pi JSONL session into a new run bundle so the earlier record remains unchanged. P1 fixture sessions are never resumable. Actual session resume through Pi still requires a live-model acceptance run.
- Samples system-wide available-memory estimates while the Pi session is active. These estimates are not Bonsai process RSS or model-only memory.
- Uses a built-in HTML/JavaScript interface without frontend dependencies. The React/TypeScript architecture in `ARCHITECTURE.md` remains a planned direction, not the current implementation.

The selected workspace is Pi's working directory, not an OS-enforced sandbox. Read-only Pi tools can still access files allowed by the host user's OS permissions. The UI currently supports one active session and does not yet provide a session history/reopen screen.
