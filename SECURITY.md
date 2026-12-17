# Security

Freefall can see an app on your screen and control it. Treat it like any tool with those powers.

## Reporting a vulnerability

Report problems in this fork privately through a security advisory on this repository, not a public issue. Problems that also exist in the original project should go to [its maintainers](https://github.com/walidboulanouar/freefall/security).

## What it does to stay safe

- **Dry-run by default.** The client clicks nothing unless you pass `--mode background` or `--mode drive` and name one app with `--private`. Drive uses your real mouse and keyboard, and needs a typed `yes` on every run.
- **Stop.** Esc twice within 1 s stops the run and releases held keys. Windows does not pass keys meant for an administrator window to Freefall, so click another window first in that case.
- **Asks first.** Sending, deleting, paying, closing and entering credentials show an Allow / Deny box. No answer, a stop or the end of the task all mean no.
- **Password fields.** Their values are never read through UI Automation, and a password field is never acted on by element. They are not covered up in the picture.
- **Local only.** The brain listens on 127.0.0.1. The MCP control port needs a random token kept in your user folder; any program running as you can read it.
- **No telemetry, no keys on disk.** Keys are read from the environment. Logs record variable names, never values.
- **Pinned dependencies,** installed into the MSI from a hash lock.

## What you should know

- Pictures of the shared app go to the AI app or model you connect. Use a local model (`ollama:`, `lmstudio:`) if that is not acceptable.
- `runs/*.jsonl` holds prompts, typed text and model output. Keep it private.
- The installer and client are not code-signed.
