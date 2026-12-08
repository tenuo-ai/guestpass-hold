# guestpass hold

**Debug the CI job that only fails on the runner, with your own AI agent.**

When a Linux or macOS GitHub Actions job fails, `tenuo-ai/guestpass-hold` keeps the runner alive for your local agent (Claude Code, Cursor or any MCP client) instead of shutting down. Your agent reads the files you allow and reruns the exact commands you allow, offline and without the job's secrets. When the agent finishes, the step ends immediately, posts a readable summary to the GitHub Actions job summary, and uploads a signed `record.json` artifact.

No SSH shell, no runner secrets in the command sandbox, and no Guestpass bridge required.

## Quickstart

### 1. Create a key on your machine (once)

Install the Guestpass CLI (`npm install -g @tenuo/guestpass`) and generate a private key that never leaves your machine:

```sh
mkdir -m 700 -p ~/.guestpass
guestpass identity --out ~/.guestpass/ci.key
```

Copy the single-line **public key** printed to stdout and save it as a GitHub repository **Variable** named `GUESTPASS_KEY` (**Settings -> Secrets and variables -> Actions -> Variables**). A public key is not a secret.

### 2. Add `tenuo-ai/guestpass-hold` to your workflow

```yaml
- name: Hold runner on failure
  if: failure()
  uses: tenuo-ai/guestpass-hold@v0.1.14
  with:
    admit: ${{ vars.GUESTPASS_KEY }}
    allow-requests: true
    read-dir: test-results
    list: .
    env-info: true
    run: |
      ["npm","test"]
    minutes: 15
```

### 3. Connect your local agent when a job fails

Open the failed step log and copy the `guestpass connect` line it prints, then run it on your machine with your private key:

```sh
guestpass connect guestpass2:... --identity ~/.guestpass/ci.key --claude
```

(`--print-config` outputs MCP JSON for Cursor or any other stdio MCP client.)

Ask your agent to inspect the failure, rerun the test, and call `guestpass_done` when finished. The runner exits immediately instead of burning the remaining `minutes`.

### 4. Verify the session record offline

The job summary shows a readable verification summary (grants, allowed and denied calls, and closing-checkpoint status). Download `record.json` from the job's artifact and verify it against the `Host evidence key` printed when you connected:

```sh
guestpass verify-session record.json --root SESSION_ROOT_KEY
```

## Ask for one more file or command at runtime

You do not have to guess every file or command before the job fails:

- **Approve in your agent's window (`allow-requests: true`):** Lets the connected agent request one more file, folder listing or exact offline command with a reason. Guestpass prompts you inside your agent's own window (such as Claude Code); a yes adds the item and reissues the grant without reconnecting.
- **Approve from a separate key (`owner: ${{ vars.GUESTPASS_OWNER_KEY }}`):** For strict key separation, pass a second public key (never the same key as `admit`) and answer requests from another terminal with `guestpass owner --remote TICKET --identity ~/.guestpass/owner.key`.

In both modes, secret files and paths outside `project` are refused before you are asked, and dynamically added commands still run offline in the runner's OS sandbox without job secrets.

## Inputs

| Input | Required | Default | Description |
| --- | --- | --- | --- |
| `admit` | Yes | | Public keys allowed to connect, one per line (repository variable). |
| `allow-requests` | No | `false` | Let the agent request one more file, folder listing or command and prompt in the agent's window. |
| `owner` | No | `""` | Separate public key that approves runtime requests via `guestpass owner --remote`. Cannot match `admit`. |
| `read` | No | `""` | Project-relative file paths to offer for reading, one per line. |
| `read-dir` | No | `""` | Folders whose non-secret files are offered at step start (up to 50 files total), one per line. |
| `list` | No | `""` | Folders whose file names may be listed (3 levels deep; `.` for the project root), one per line. |
| `env-info` | No | `false` | Offer runner OS, architecture and project tool versions. |
| `run` | No | `""` | Exact offline command arrays in JSON (for example `["npm","test"]`), one per line. |
| `project` | No | `.` | Project directory on the runner. |
| `minutes` | No | `15` | Maximum minutes to keep the runner alive (1 to 60). |
| `artifact` | No | `guestpass-record-<job>-<index>` | Name of the uploaded `record.json` artifact. |
| `allow-forks` | No | `false` | Set `true` to run on pull requests from another repository. |

## Security and transport

- **Runners supported:** Linux (`x64`, `arm64`) and macOS (`arm64`, `x64`). Release tags run bundled binaries verified by SHA-256.
- **OS command sandbox:** Shared commands run offline (Landlock and network namespaces on Linux; Seatbelt `sandbox-exec` on macOS) for at most 60 seconds, with job secrets stripped from the environment and secret filenames blocked. On Ubuntu 23.10+ runners, the action installs an AppArmor profile for the `guestpass` binary alone.
- **Transport:** Traffic travels end-to-end encrypted over iroh QUIC through the iroh relay with no Guestpass bridge in the path. The relay sees only encrypted packets and cannot read tool calls, results or forge grants.
- **Built on Tenuo:** Each session mints a signed [Tenuo warrant](https://tenuo.ai/concepts#what-a-warrant-changes) checked on the runner on every call.

## Links

- Main repository: [tenuo-ai/guestpass](https://github.com/tenuo-ai/guestpass)
- Full CI debugging guide: [docs/ci-debugging.md](https://github.com/tenuo-ai/guestpass/blob/main/docs/ci-debugging.md)
- Forkable demo repository: [tenuo-ai/guestpass-hold-demo](https://github.com/tenuo-ai/guestpass-hold-demo)
