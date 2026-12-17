# FreeFall Mod (Windows)

A Windows-only fork of [Freefall](https://github.com/walidboulanouar/freefall): a screen agent that sees an app, plans steps and does them. This fork removes the macOS and Linux apps and adds a mode that stays connected, so an AI app such as Claude can work in a Windows app over MCP.

**Status:** preview. It controls one app at a time, in Background mode or in one-app Drive mode. Whole-desktop control is not available yet.

## What is in here

| Folder | What it is |
|---|---|
| `clients/windows` | The Windows client: screen capture, UI Automation, input, the Esc-twice stop, the Allow / Deny box, and the MSI build |
| `clients/core`, `clients/protocol` | The client's OS-neutral rules and the messages it exchanges with the brain |
| `src/freefall` | The brain (Python): planner, safety checks, MCP server, command line |
| `protocol` | The message format, as JSON Schema |
| `tests`, `scripts` | The brain's tests, and the installer's dependency lock |

## Install

GitHub builds the installer. In this repository open **Actions**, pick the latest **CI** run with a green check, and download **freefall-windows-msi** under Artifacts (kept for 14 days). If there is none, open **CI** and click **Run workflow**. Unzip it and run the `.msi`.

The installer is not signed, so Windows SmartScreen may warn you. It needs administrator rights, installs to `C:\Program Files\Freefall` and adds `freefall-windows` to PATH.

## Let Claude work in an app

1. Open the app, for example Notepad. Then, in PowerShell:

   ```powershell
   $env:FREEFALL_DECIDER = "local"     # safety rules on this PC; no model key needed
   freefall-windows --serve --mode background --private notepad
   ```

   Freefall lists who can receive pictures of the app and waits. Press **Enter** to accept. It asks again only when that list changes.

2. In Claude Desktop, go to **Settings > Developer > Edit Config** and add this inside `mcpServers`:

   ```json
   "freefall": {
     "command": "C:\\Program Files\\Freefall\\brain\\python\\python.exe",
     "args": ["-I", "-B", "-m", "freefall.cli", "mcp"]
   }
   ```

3. Quit Claude fully and open it again. Ask it to look at the app with Freefall.

`--private` takes the program's file name without `.exe`. To work in another app, press Esc twice and start again with its name.

| MCP tool | What it does |
|---|---|
| `freefall_observe` | The latest picture of the app, the mode and the tasks |
| `freefall_act` | Runs command lines (`click`, `type`, `press`, `scroll` ...) through the safety checks |
| `freefall_run_task`, `freefall_task_status`, `freefall_tasks` | Give Freefall's own model a whole task and follow it. Needs that model's key |
| `freefall_decide` | Asks yes/no, choice or score questions about the picture |
| `freefall_stop`, `freefall_set_mode` | Stops everything, or changes mode while idle |

`freefall_act` answers `sent` when Windows took the input. That does not prove the app did something, so the AI should look at the next picture, which is always taken after the step.

### Drive mode: shortcuts and real clicks in one app

Background mode cannot send Ctrl, Alt, Shift or Win shortcuts, and some apps ignore its clicks. Drive mode uses your real mouse and keyboard in the one app you name:

```powershell
$env:FREEFALL_DECIDER = "local"
freefall-windows --serve --mode drive --private notepad
```

- It asks you to type `yes` every time. Pressing Enter alone, or `--yes`, does not allow it.
- It brings the app to the front when it acts, so do not type elsewhere while it works. Moving the mouse or typing during a step interrupts it.
- It stays in that app: Win-key shortcuts, Alt+Tab, Alt+Esc and Ctrl+Esc are refused, and so are clicks on any other window.
- Esc twice and the Allow / Deny box work as in Background mode.
- It starts its own brain. Close any open "Freefall brain" window first.

If another program already uses port 8765, Freefall takes the next one and tells you the `FREEFALL_PORT` value to add under `"env"` in that entry.

With no session running (before you start one, or after Esc twice), the MCP server refuses everything. It never looks at the screen itself.

## Safety

- **Esc twice** within a second stops everything and disconnects. It may not work while a window running as administrator has focus; click another window first.
- **Allow / Deny box** before steps you cannot undo, such as deleting, sending, paying or closing (a close button counts as well as a shortcut). Deny is the default button, and no answer means no.
- **One app only** with `--private`: nothing else is captured or clicked. Windows draws a yellow border around what is shared.
- **Password fields** are never read. Their place in the picture is whatever the app shows, which is normally dots.
- **What leaves your PC:** pictures of the shared app go to the AI you connect. Freefall itself has no telemetry.

Do not use it on a server, a firewall or a client's live system until you have tested it on something that does not matter. See [SECURITY.md](SECURITY.md).

## Use Freefall's own model

Without an AI app, Freefall can plan with a model of your choice. Set its key and pass one task:

```powershell
$env:OPENROUTER_API_KEY = "your-key"
$env:FREEFALL_PROVIDER = "openrouter:anthropic/claude-haiku-5.5"
$env:FREEFALL_DECIDER = "local"
freefall-windows --mode background --private notepad --text "write a short shopping list"
```

| Provider string | Uses |
|---|---|
| `openai:<model>`, `anthropic:<model>`, `gemini:<model>`, `deepseek:<model>` | That company's API |
| `openrouter:<model id>` | Any model on OpenRouter |
| `ollama:<model>`, `lmstudio:<model>`, `vllm:<model>`, `openai-compatible:<model>` | A model on your own computer or server |
| `fake:demo` | A scripted demo, dry-run only. No key |

Keys are read from the environment and never written to disk. See `.env.example`.

### Voice that stays on your PC

The command line can listen too: `freefall run --voice` (needs the `voice` extra). `--stt whisper-local` sends the audio only to a Whisper server on this PC at `127.0.0.1:8178`, for example [whisper.cpp](https://github.com/ggml-org/whisper.cpp) started with `whisper-server --host 127.0.0.1 --port 8178 --inference-path /v1/audio/transcriptions -l auto -m <model>`.

## Develop

You need Python 3.13, Rust 1.98.1 and the Visual Studio Build Tools (C++).

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"
.\.venv\Scripts\python -m pytest                                    # the brain
$env:FREEFALL_PYTHON = "$PWD\.venv\Scripts\python.exe"
cargo test --locked --manifest-path clients\Cargo.toml              # the client, with the real brain
pwsh clients\windows\packaging\build-msi.ps1 -HostPython python     # the installer
```

After changing a dependency in `pyproject.toml`, run `python scripts\brain_lock.py lock` (needs uv). How each part of the client works is in [clients/windows/README.md](clients/windows/README.md).

## Credits and license

MIT. Built on [Freefall](https://github.com/walidboulanouar/freefall) by its contributors; see [LICENSE](LICENSE).
