# apiagent / apicodex / apiclaude / apiagy

Cross-platform API profile launchers for Codex CLI and Claude Code, plus a Windows launcher for Antigravity.

- `apicodex` manages Codex API and named ChatGPT profiles under `~/.codex-api`.
- `apiclaude` manages Claude Code API nodes in `~/.apiclaude_config.json`.
- `apiagent` is a shared entrypoint for both.
- `apiagy` manages isolated Google logins and AnyRouter Gemini API profiles on Windows.

The Python CLI launchers protect API keys and tokens with Windows DPAPI or the
macOS login Keychain. Their JSON/TOML config files contain only profile metadata
and credential references.

## Requirements

- Python 3
- Codex CLI available as `codex` for `apicodex`
- Claude Code CLI available as `claude` for `apiclaude`
- CLIProxyAPI (CPA) v7.2.101 or newer for new Codex-to-Claude bridge nodes
- Optional: LiteLLM 1.93.0 or newer for legacy bridge nodes created before CPA
- Optional: `cryptography` for cross-device upstream sync and Windows OAuth JSON import
  (`python -m pip install cryptography`)

Check:

```bash
python3 --version
codex --version
claude --version
```

On Windows:

```powershell
python --version
codex --version
claude --version
```

## Antigravity accounts and AnyRouter on Windows

Run `apiagy.bat` from the checkout, or `apiagy` if the launcher is on PATH.
The CLI uses the installed `agy.exe` on PATH, and Desktop uses the installed
official Antigravity app. Updates made through the official installation take
effect on the next `apiagy` launch. The managed data directory under `~/.apiagy`
requires Windows EFS support.

```powershell
apiagy account import-windows A
apiagy account login B
apiagy
```

`import-windows` saves the existing native login under the supplied name. `login`
opens the official Antigravity authorization flow. A previously created and
EFS-encrypted native login file can be saved with `apiagy account import-encrypted
NAME FILE`.

- `[0] Default` opens an A/B account menu and uses the **real official environment**.
  It switches the native Windows login and keeps the official CLI history at
  `~/.gemini/antigravity-cli`. It does not create a new history snapshot.
- `[1] A`, `[2] B`, and other named profiles start with empty histories and keep
  their own conversations. Two different named accounts can run at the same time.

Use `apiagy default B -- --continue` to resume the latest default conversation
with B, or `apiagy B -- --continue` to resume the latest conversation in B's own
profile. The launcher serializes use of a shared profile or of the same account.
It keeps saved credentials in `SecureStore` and only stages an EFS-encrypted
native login file for the running `agy` process. A refreshed login is saved before
that file is removed. Default uses Windows Credential Manager instead of a staged
file and requires the official App/CLI to be stopped before switching accounts.
If the launcher exits unexpectedly, the encrypted file can
be recovered on the next launch once the previous process has exited.

### Google Desktop accounts and official Default

The same menu is available through `apiagy --desktop`:

```text
[0] Default (official history) -> A / B
[1] A
[2] B
[3] AnyRouter (when configured)
```

```powershell
apiagy --desktop
apiagy --desktop A
apiagy --desktop default B
```

Default launches the unmodified official App with its existing window profile and
`~/.gemini/antigravity` history. Selecting A or B underneath Default changes the
native Windows login, while preserving each official surface's existing history.
The previous login is retained in SecureStore before switching. Running official
App/CLI processes block the switch; the launcher does not close them. The old
managed Default snapshot from earlier launcher versions remains untouched at
`~/.apiagy/profiles/default`, and is no longer the Default menu's active history.

The outer A/B entries use `~/.apiagy/profiles/<account>` as their home. A verified
Windows junction maps `.gemini/antigravity` to that same account's existing
`.gemini/antigravity-cli` directory, so Desktop and CLI read and write the same
conversations without copying databases. A and B remain separate; their Electron
window data lives in `~/.apiagy/desktop/accounts/<account>/electron`.
The same account's CLI and Desktop take turns using the history and credentials;
different accounts can run concurrently. Existing conflicting directories are
retained and reported instead of replaced.

The CLI and Desktop account menus show the saved email alongside its alias
when available. Selection still uses the alias. Isolated Windows Desktop
windows use the account email or AnyRouter in the title so concurrent instances
are easier to distinguish. Each isolated instance has its own Electron data
directory. The Windows launcher requests a dynamically assigned local debugging
port for Desktop integrations.

At startup isolated Desktop profiles mirror official plugins into their own
`.gemini/config/plugins` directory. Local plugin settings and locally edited
`AGENTS.md` take precedence. Existing unmanaged plugin directories stay
independent. To keep a managed plugin independent, create a sibling file named
`<plugin-name>.standalone` before the next launch. Otherwise files in managed
plugin directories follow the official copy, including removals.

Named Desktop credentials are staged only in EFS-encrypted files while the App
runs, checked against the selected identity, and saved back to SecureStore before
cleanup. A surviving native backend blocks cleanup/relaunch. After an interrupted
worker, verified credentials can be recovered; the previous encrypted staging
files are retained under that Desktop profile's `recovered` directory.
Both A/B logins, concurrent native App workers in no-window mode, Desktop-to-CLI
listing/loading, and CLI-to-Desktop sidebar history/reply visibility have been
verified. The official Default switch has not been exercised against a live user
window; its running-process guard and Windows credential round trip were verified
without changing the original login.

### AnyRouter Gemini Neon

Import the keys already saved under the Codex `anyrouter` profile:

```powershell
apiagy api import-codex anyrouter --dry-run
apiagy api import-codex anyrouter
apiagy
# Or open the API profile directly:
apiagy anyrouter
apiagy anyrouter -- --continue
apiagy api list
apiagy api use anyrouter account-2
```

The main menu adds `AnyRouter (isolated API history)` after the Google accounts.
Interactive launches offer the imported key names; Enter keeps the last selection
and `q` cancels. Noninteractive launches use that saved selection. Both keys share
the AnyRouter history under `~/.apiagy/api-profiles/anyrouter`, separate from
Google A/B, managed Default, and ordinary `agy`. A Google login is not required.
`apiagy any` is also accepted unless that name belongs to an existing Google account.

The initial model is agy's built-in `Gemini 4 Neon (Medium)` at
`https://anyrouter.top`, using the native Gemini API mode. `/model` can change the
model within this profile. The CLI adds the Gemini API path itself;
the base URL does not include `/v1`. User theme, trust, and other settings remain
in this API profile. API keys are copied into independent SecureStore entries,
read back for verification, and passed only through the child's environment.
The Codex/Claude selections and credentials are not changed. Re-import refuses
to overwrite an existing API profile. Changing or removing the source keys later
does not update these independent copies.

Only one process may use the AnyRouter history at a time. Google profiles can run
alongside it. `--settings`, login/storage overrides, and remote-agent options are
rejected for this managed API entry to preserve its authentication and data scope.
Upstream availability and tool support still depend on the selected key and model.
Configuration follows Google's [API authentication](https://antigravity.google/docs/install?tab=cli)
and [settings schema](https://antigravity.google/schemas/v1/settings.json).

### AnyRouter Desktop on Windows

With the same imported keys, select AnyRouter in the Desktop menu or launch its
separate Desktop profile directly:

```powershell
apiagy --desktop
# Direct AnyRouter entry:
apiagy anyrouter --desktop
# Choose a saved key explicitly:
apiagy --desktop --key account-2
```

After choosing AnyRouter, interactive startup offers both key names. Desktop remembers its own last
selection; `apiagy api use` continues to select the CLI key independently.
Both Desktop keys share `~/.apiagy/desktop/anyrouter/home`; the Electron window,
cache and logs use the adjacent `electron` directory. This Desktop history is
separate from the AnyRouter CLI, Google A/B, managed Default, and ordinary agy.
Close only the AnyRouter Desktop window before changing its key. Starting it
again while it is running refuses without activating or changing other windows.

On Windows each AnyRouter Desktop launch updates the `codex-tui` and
`remote-desktop-kiwi` skill entries from `~/.gemini/config/skills`. The entry
points run the original scripts with the Windows user profile in a child process.
The CLI thread pointer stays private. Desktop thread guards remain shared.
The allowlist lives in `apiagy_shared.py`. A same-name local skill, an edited
managed file, or a local MCP override takes precedence. The sync never deletes
local files or publishes channel tools back to the official profile.

Overleaf uses the existing SJTU project and bearer variable from the matching
official and public MCP definitions. Its stdio adapter needs Python 3.11+ for
TOML, reads the token at runtime, and accepts only the configured SJTU project
endpoint. No token is written into the desktop configuration. The adapter
expects the project's JSON responses and stops on redirects. Update the
launcher, `apiagy_shared.py`, `apiagy_skill_host.ps1` and `apiagy_overleaf.py`
together. Other Antigravity accounts and the AnyRouter CLI are unaffected.

The app uses its native
[Enterprise Gateway](https://docs.cloud.google.com/gemini/enterprise/docs/ai-developer-tools/connect-enterprise-gateway)
with the native thinking levels in the model selector:

| Model | Thinking levels |
| --- | --- |
| Gemini 4 Neon | Low, Medium, High, XHigh (Extra) |
| Gemini 4 Carbon | Low, Medium, High |

These levels are recognized by the installed app and match Google's
[model guidance](https://antigravity.google/docs/models). The native backend sends
the selected `thinkingLevel` to the corresponding base model; the gateway preserves
it. Neon High remains the initial default, and saved model choices are preserved. Updated
model choices take effect on the next launch; an already running instance is not
reconfigured or restarted. Availability of either model depends on AnyRouter.
A small authenticated loopback gateway converts
protobuf JSON integer strings in tool schemas (such as `maxItems: "12"`) to
numbers accepted by AnyRouter. It preserves the tool definitions and streams
Gemini responses; no OpenAI protocol conversion or application patch is used.
For slow streaming requests the gateway waits up to 180 seconds for the first
upstream data. It sends blank lines to Desktop every 30 seconds while waiting
and stops doing so once the data starts. It never resubmits a slow request.
The upstream key stays in SecureStore and the background worker's memory;
Desktop receives only a temporary local gateway token. Only the configured Neon
and Carbon model routes are allowed. The worker runs without
a console and shuts down its gateway when this app process exits.

The profile uses EFS and isolated home/application/cache/temp paths. Its automatic
app updates and background-on-close setting are disabled so closing the window
exits this instance and it does not update the shared app installation.
The launcher checks the running backend's gateway authentication and model list.
A machine-wide Antigravity administrator policy blocks this launcher. Google
login data and existing app windows are not
copied, stopped, or reconfigured. Validation includes both keys continuing one
native Desktop-backend conversation, a real installed app window, and a file
read tool call through that window's backend. Carbon's native model listing and
all seven thinking-level request paths have been checked with an isolated native
backend. Minimal real requests succeeded at all four Neon levels. Carbon still
returned an empty upstream response in the latest check, so successful Carbon
generation has not been verified. Optional app features have not been individually tested.

## Hide and restore API profiles

Use `archive` to hide seldom-used API profiles from the launch menus on this
device. The original registrations, keys, directories and history stay in
place. New profiles appear automatically. Google and ChatGPT account menus
are independent of API archiving.

```bash
apicodex archive relay backup --dry-run
apicodex archive relay backup
apiclaude archive codex-relay
apiagent list --archived
apicodex list --all --json
apiclaude list --archived
apicodex --api-profile relay
apicodex restore relay
apiclaude restore codex-relay
```

Both `list` and `--api-list` default to visible entries. Use `--archived`
for hidden entries or `--all` for both. Archived entries include `archivedAt`
in JSON. Menu numbers are recalculated, so use names in scripts. An explicit
`--api-profile NAME` launch leaves the entry archived. A Claude bridge can
still use its Codex profile, and either entry can be archived independently.
Restore a profile before replacing it through setup or unregistering it.

Archived entries are skipped by the sync menu, untargeted sync exports,
automatic model refresh and `apicodex models refresh --all`. Explicit named
exports and model refreshes remain available. Local visibility is stored in
`~/.codex-api/profiles.archive.json` and `~/.apiclaude_config.archive.json`.
The visibility files contain only a version, profile IDs or node names and
timestamps. They are excluded from upstream sync bundles.

For Antigravity on Windows, use `apiagy api archive anyrouter`,
`apiagy api list --archived` and `apiagy api restore anyrouter`. CLI and
Desktop share the local visibility setting. Explicit `apiagy anyrouter`
and `apiagy --desktop anyrouter` launches still work.

## Sync API upstreams between devices

On Windows and macOS, `apiagent sync`, `apicodex sync`, and `apiclaude sync`
run the same commands for both launchers. Install the optional `cryptography`
package in the Python environment used by the launchers on each device. Use
`python3` in place of `python` on macOS when needed.

On the source, run `apicodex sync` or `apiclaude sync` to see the eligible
upstreams. Enter one number or a list such as `1,3`. Codex and Claude entries
have separate numbers, including when they share a name. Next choose the
destination device numbers from the online Taildrop list, or enter `0` to
save the encrypted bundle locally. Enter a strong passphrase in the hidden
prompt. The bundle is saved under `~/.apiagent-sync`.

The explicit export command accepts a filename. Repeat `--to` for multiple
Taildrop devices and `--name` for selected upstream names. Omit `--name` to
export all portable upstreams.

```text
apiagent sync export upstreams.apisync --to work-pc --to my-mac
```

On each destination, use the file from Downloads and enter the same bundle
passphrase. `--dry-run` previews new upstreams and any eligible key updates.

```text
apiagent sync import ~/Downloads/upstreams.apisync --dry-run
apiagent sync import ~/Downloads/upstreams.apisync
```

The bundle contains the upstream names, URLs, model defaults, and API keys,
including named keys. It uses AES-256-GCM with a passphrase-derived Scrypt key.
Import writes keys to Windows DPAPI or the macOS login Keychain. New nodes use
device-local isolated directories. The bundle excludes account logins, bridge
nodes, conversation history, and device-specific paths and proxy settings.
Loopback endpoints are skipped. Private network URLs still require a route
from the receiving device.

By default, imports preserve same-name entries. For a later key rotation,
preview and then import with `--update-keys`. This merges keys by name when
the upstream URL matches, preserving the local active choice and other local
settings. Reimporting identical keys has no effect. Launch the client again
to use an updated key.

## CLI launch and configuration safety

On Windows, recognized Claude npm shims launch their installed native executable
or JavaScript entry directly, keeping prompt text out of `cmd`. Unknown batch
launchers reject shell-sensitive arguments; use a native executable for arbitrary
prompt text. Python's [batch-file security notes](https://docs.python.org/3/library/subprocess.html#security-considerations)
and Microsoft's [cmd reference](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/cmd)
describe why Windows batch arguments need separate handling.

Claude configuration updates use a process lock and atomic file replacement.
Independent edits are merged; conflicting edits to the same setting require
reloading before retrying. An unreadable configuration is retained and reported,
rather than treated as an empty node registry.

Removing a Codex API Profile archives its directory before changing the registry
or clearing its credential. A registry write failure restores the directory when
the original path is still free; otherwise the retained archive is reported for
manual recovery. Delegated turns with an unconfirmed or malformed start response
release their runtime and account lease, retaining the thread for explicit retry.

## Named ChatGPT subscription accounts

Running `apicodex` always offers `[0] Account login`, followed by numbered API
profiles. Account login opens a second menu: `[1] Official login`, named accounts,
and `[a] Add profile`. The official entry launches ordinary Codex with `~/.codex`;
it reuses the existing login and lets Codex handle authentication when needed.
The same selection works with `apicodex --desktop`.

For Codex TPS, every login selected through `[0] Account login` uses read-only
session-log statistics, including named subscription accounts stored under
`~/.codex-api/accounts/`. These launches bypass API capture preparation and
retain their official connection route. API-key profiles now also use read-only
session-log statistics. TPS never redirects either login mode through a monitor.

On Windows, Desktop and non-interactive `exec` / `e` launched through ApiCodex
also collect native reasoning audit metadata into each profile's
`CODEX_HOME/audits/native-reasoning.jsonl`. TPS discovers these files automatically;
closing or reopening TPS does not control requests or collection. The collector
keeps only effort, model, time and correlation identifiers, without additional
diagnostic prompt/response bodies or credentials. A missing server effort echo
remains unknown. Reopen existing clients through ApiCodex after updating to enable
collection for new replies. Interactive CLI behavior stays native; it does not
enable full diagnostic files or automatically insert a remote backend.

The Windows entry is compiled once with the system .NET compiler and cached in
`native-audit/` beside the launcher. It uses the selected Desktop's bundled core
and sibling sandbox helpers. If setup or metadata writing fails, the normal
client path remains available with a warning. Auxiliary clients that inherit a
cached entry without its audit launch context fall back to their native binary.

Add profile offers browser login, device login, or an explicitly selected OAuth
JSON file. It suggests the account email as the profile name; accept it or enter
a short alias. Codex's account response exposes an email, not a separate public
OpenAI username. Directory IDs stay stable when names change, and previous names
remain usable as aliases:

```powershell
apicodex account add
apicodex account import --file D:\private\account.json --dry-run
apicodex account import --file D:\private\account.json
apicodex account rename user@example.com short-name
apicodex --account-profile short-name
apicodex --desktop --account-profile short-name
```

Run ordinary `codex` to keep using the default official account. A named ChatGPT
profile uses a separate `CODEX_HOME` under `~/.codex-api/accounts/<stable-id>`;
its official Desktop window also uses a separate `~/.apicodex-desktop/<stable-id>`.
The default account's credentials are never automatically copied or changed.
Profiles and nodes are managed through the CLI. The retired Web and Tauri
management interfaces have been removed.

```powershell
apicodex account add planning --model gpt-6-astra
apicodex account add execution --model gpt-5.6-sol
apicodex account login planning
apicodex account login execution
apicodex account list
apicodex --account-profile planning
apicodex --account-profile execution --model gpt-5.6-sol
apicodex --desktop --account-profile execution
```

For a bounded task with machine-readable results, put `exec` immediately after
the account selector and pass the official CLI options after it:

```powershell
apicodex --account-profile execution exec --model gpt-5.6-luna -c model_reasoning_effort=max --sandbox read-only --json "Read README.md and summarize the account isolation rules."
```

`exec --json` (also `e --json`) streams official task events, including the final
result; `--api-list --json` continues to list profiles. Model and reasoning
overrides apply to this invocation without changing the saved account default.
This launches one task and returns its output; it does not add an automatic
cross-account scheduler or authorize third-party connectors.

Background `exec` sessions are excluded from Desktop's default history list.
For a delegated task that must also appear in Desktop, use the official
app-server to create a persistent thread with its initial `cwd` equal to the
Desktop project root and `projectId` set to that project's ID, then assign a title.
Keep each task's inputs and outputs in a separate subdirectory. Assigning a
project or changing the resume directory afterward is not sufficient evidence
of Desktop grouping. Verify the directory-filtered thread list and the refreshed
Desktop view. Local task records live under `子代理任务/`, which is ignored by
Git; the official account
home continues to manage the original session storage.

`add NAME` creates metadata/configuration only; `add` without a name opens the
guided login/import flow. Normal CLI/Desktop launches reuse
the selected profile's stored authentication and let official Codex refresh it;
they do not call login, inject API keys, or query an API provider's model list.
The explicit `account login` command first asks official Codex to read/refresh
cached authentication and opens the official login flow only when needed.
While a managed CLI/Desktop session is running, login only reads the cache;
that running official client owns refresh. `status --refresh` requires those
sessions to be closed; ordinary `status` remains available. Wrapper account
checks and management operations are serialized. If a permanent auth error
coincides with changed official ciphertext, the check reloads once without
requesting another refresh before reporting that login is required.
For device authorization use `account login NAME --device-auth` (subject to
account/workspace support). Temporary network errors do not clear stored auth
or trigger a replacement login. Credentials use official `keyring` storage,
without a plaintext fallback. The account must itself have access to the model
you select; the example model names do not grant model access.

To import an explicitly selected official `auth.json` export or Cockpit Tools
OAuth export on Windows:

```powershell
apicodex account import execution --file D:\private\account.json --dry-run
apicodex account import execution --file D:\private\account.json
apicodex --desktop --account-profile execution
```

`import` creates a new profile; if you already used `account add`, pass `--update`
to explicitly import into that existing profile. It accepts the official nested
`tokens` object and Cockpit's flat token export (including single-entry arrays).
For a multi-account array, choose one with `--index N`, starting at 1. Preview
shows only masked identity, expiry, and whether a refresh token exists; decoded
claims do not prove identity or service access. Both `id_token` and `access_token`
are required. Without `refresh_token`, the imported login cannot renew itself.
Access-only, API-key, and agent-identity exports are rejected; use official
login for these subscription profiles instead.

Only import loads the optional `cryptography` package. It writes the official
age-encrypted `secrets/codex_auth.age` and stores its passphrase in the Windows
credential manager under the official path-derived identity. It verifies local
readback and official Codex recognition before recording success, preserving
unrelated secrets and backing up previous ciphertext for an explicit update.
Failed verification or registry persistence restores the prior auth only if
the transaction's ciphertext/key are still current. If official Codex has
written a newer store in the meantime, it is retained and a conflict is reported;
check account status before retrying. The source
file is never changed, registered as a startup source, or copied into the profile.
Subsequent launches use the official refreshed credentials.

The official store in each named account home is the sole credential source
for both its CLI and Desktop. Explicit `--update` reads that latest store before
writing: it rejects a different account/user, removal of a stored refresh token,
and older or ambiguously ordered credentials. Ordering uses `last_refresh` or
access-token issuance time, rejects time/expiry regressions, and never uses file
mtime or expiry alone. These local checks do not validate tokens with the server.
An identical token bundle is a no-op and cannot advance the stored refresh time.
For exports without enough ordering information, use official `account login`
instead of overwriting a usable login. `--dry-run` is only an export preview;
it does not read the target credentials or certify that an update will be accepted.

Imports still require managed sessions to be closed. Ciphertext/key revision
checks detect intervening writes before replacement and rollback, but wrapper
locks cannot coordinate unrelated clients that bypass the launcher. No second
token database, periodic refresher, or Cockpit account-store integration is added.

Reimporting an identity already recorded by this importer reuses its existing
profile unless `--update` explicitly replaces that profile's login. Reuse does
not check or restore authentication: after logout, use `account login NAME`, or
explicitly import a current export into that existing profile with `--update`.
Accounts
created through browser login have no import identity marker; their existing
profile also requires explicit `--update`. This is not live synchronization with
Cockpit: refreshing the same copied account in both tools can invalidate an old
refresh token. Use one active owner for each imported credential chain; separately
authorized sessions are not the same copied chain. Accounts remain independent.
macOS supports official account login and isolated Desktop instances. The OAuth
file-import adapter currently supports Windows only.

```powershell
apicodex account status execution --json
apicodex account status execution --refresh
apicodex account model execution gpt-6-astra
apicodex account logout execution --dry-run
apicodex account logout execution
apicodex account archive execution --dry-run
apicodex account archive execution
```

Status reports official local authentication recognition, not a successful
model request. Close that profile's CLI/Desktop sessions before logout or
archive. Logout clears only its official login. Archive retains its credentials
and history, moves its directories before unregistering it, and records the
original paths in `archived-profiles/<id>/profile.json`. It does not sign out
other accounts. To undo an archive, close its sessions, restore `home` and
`desktop` to the manifest's original paths and restore the manifest's `profile`
entry to `profiles.json`; the original path matters because official keyring
storage is tied to `CODEX_HOME`. Do not overwrite an existing profile or restore
while another profile-management operation is running.

### Shared resources for named accounts

Named accounts follow the official default account's resources automatically:

- `skills`, `rules`, and `prompts` link to the same paths under
  `~/.codex`. Windows uses directory junctions without administrator privileges;
  other platforms use directory symlinks. Adding a Skill through a named
  account's `skills` directory therefore writes directly to the shared source.
  User-wide `~/.agents/skills` and personal `~/.agents/plugins` remain shared too.
- `plugins/cache` stays inside each account home. A former shared-cache link is
  backed up and replaced with a local copy; subsequent synchronization leaves
  that cache to the official plugin installer. This lets browser runtime code
  resolve inside Desktop's account-specific trusted-code paths.
  The generated local `openai-bundled` marketplace path also follows the
  selected account. Custom and remote marketplace sources keep their own paths.
- `AGENTS.md`, `AGENTS.override.md`, and `hooks.json` follow the default source
  by atomic copy on each launch, including source deletions. Edit those files
  in `~/.codex`. Hook review/trust state in each account's `config.toml` stays
  independent; a changed hook definition requires review again.
- MCP definitions, plugin/marketplace declarations, Skill enablement, feature
  flags, interface settings and common permission settings follow the default
  `config.toml` on launch. Account model choices, provider/authentication fields,
  trust/history and runtime data remain separate. A shared feature setting
  cannot disable named-account encrypted authentication.
  Desktop's generated `node_repl` MCP and account-bound delegation MCP remain
  local; resource synchronization neither imports nor removes those definitions.

For a named profile, `mcp add/remove` and plugin/marketplace management commands
update the default source, then synchronize that profile. Other accounts pick
up the change at their next launch. MCP OAuth login/logout and connected-service
authentication remain account-specific; sharing definitions does not share
service credentials or account entitlements. Already open sessions may require
restarting to read configuration changes.

```powershell
apicodex account sync --all --dry-run
apicodex account sync --all
apicodex account sync short-name
apicodex --account-profile short-name mcp add example -- example-mcp
```

Before replacing local resources, synchronization retains originals under the
named home's `.account-resource-backups/<id>`. Local-only user files are copied
and checked into the default resource source; default files win same-path
conflicts, with originals retained in the backup. Generated `.system` Skills
follow the default runtime. Unknown local nested links stay in the backup for
manual review. Dry-run previews directories and config changes; it does not
enumerate file conflicts or detect live file locks.

If an open Desktop locks a former shared `plugins/cache` link, that link stays
in place and the command reports deferred migration; close that account's
Desktop and relaunch or run `account sync NAME` to retry. An already local cache
is never moved. Other resource sharing still completes.
Windows resource copying uses extended paths so moving a deeply nested plugin
into the backup directory does not omit files or fail at the legacy path limit.
A failed resource step retains originals/backups; previously completed steps
are not rolled back as a global transaction. To recover a local variant, close
the account's sessions and copy the desired backed-up files into the shared
source. Do not recursively delete a junction or overwrite authentication data.
Neither credentials, histories, databases nor plugin runtime/staging directories
are linked to the default account.

### Cross-account delegated tasks (local MCP)

Keep the original Codex Desktop/CLI and let its model dispatch bounded tasks to
a named ChatGPT account through the official app-server. No subscription-to-API
proxy or custom Codex build is required. Credentials remain in each account's
official home; ordinary official requests maintain them.

```powershell
apicodex delegate install --source-home "C:\Users\YOU\.codex-api\profiles\planning" --target-account execution --workspace "D:\project" --sandbox workspace-write --dry-run
# Review the preview, then repeat without --dry-run.
```

The source can be an API profile or a named account home. Each source gets its
own settings and config backup. Repeat `--workspace` / `--target-account` for
additional explicit roots/accounts. Account resource synchronization preserves
this source-owned MCP entry. Reload MCP tools or open a new session to activate;
existing windows are not restarted. To disable it, set `enabled = false` in
`[mcp_servers.apicodex_delegate]`; task histories and artifacts remain.

For use from any project directory, replace all `--workspace` arguments with
`--all-workspaces`. This selects `workspacePolicy = "any"`; each `spawn` must
still pass an existing absolute project `cwd`. The worker sandbox applies to
that task's cwd, not to an entire drive. Existing installations without this
setting retain their original allowlist behavior. Keep `--trust-tools` when
reinstalling if you have already explicitly approved those three tool policies.

The optional `skills/plus-agent` folder contains a concise skill for this MCP.
Copy it to the user's `~/.agents/skills/plus-agent` directory for discovery
across projects. Invoke `$plus-agent` with a task, or select it from the client’s
Skills picker (`/skills` in Codex CLI). For example:

```text
$plus-agent Ask account B to review this project's error handling; you verify the findings.
```

The skill chooses the current project cwd and handles dispatch, waiting and
verification, without requiring project-specific AGENTS.md additions. It also
supports normal implicit matching when the user requests B/Plus delegation.
The source profile must still have this MCP configured: user-level skill
discovery does not register the server in unrelated accounts/profiles. Reload
MCP or start a new session after upgrading an already-running controller.

By default, official MCP approval rules still apply to dispatch, follow-up and
interruption. With `approval_policy = "never"`, those calls can be rejected
before reaching the controller. After explicitly deciding to trust this local
controller for its configured accounts/projects, add `--trust-tools` to install
(preview with `--dry-run` first). It sets official per-tool `approval_mode =
"approve"` only for `spawn`, `send_message` and `interrupt`; it does not change
the worker sandbox or other tools' approval policies. Reinstall without that
flag to remove this explicit trust. Do not relabel writes as read-only to avoid
approval, and do not enable trust in response to a rejection without user consent.

The model receives `list_accounts`, `get_usage`, `spawn`, `list_tasks`, `wait`, `send_message`
and `interrupt`. Pass the current project `cwd` when spawning, use a stable
`request_id` for retries, and wait for a confirmed terminal status before final
acceptance. Follow-ups resume the same official B thread/account. Only the
parent thread identified by official MCP metadata can operate its tasks. One
delegated task per target account may run at a time across controllers; no
automatic account/model fallback occurs. A disconnected controller reports
`detached`; continuation is blocked while another controller holds the account.

`get_usage` reads the selected account's official `account/rateLimits/read`
endpoint without starting a model turn, forcing login/refresh, or consuming a
reset credit. It reports remaining percentages, window durations, Unix reset
times and a `guard.allowNewCalls` decision. No extra tool approval is configured
for this read-only query.

The controller reserves **10%**: before starting a new task, resuming a completed
task, or steering running work, it fetches fresh usage and refuses that new call
when any reported 5-hour or 7-day bucket has 10% or less remaining. Official
usage restrictions, incomplete data, missing permission, stale reset data and
query failures also block new calls. Multiple buckets are checked conservatively
and are not summed or guessed to be interchangeable model budgets.

A refusal returns `status = "quota_blocked"`. A blocked follow-up also returns
`accepted = false` and the original `taskStatus`; its existing answer/thread are
retained. Already-running work may finish, and `wait`/`interrupt` stay available.
After a fresh healthy reading, explicitly continue the original task, or retry
the same request ID and arguments when a blocked spawn never created a thread.
Reset timestamps alone do not authorize recovery; no automatic retry, reset-credit
spending, fallback account or forced interruption is performed. One running task
or concurrent use elsewhere may consume part of the reserve: this is an admission
check, not an exact quota cap. The Plus skill follows these same rules.

`spawn` defaults to `context=none`: send a concise task brief containing necessary
facts, file paths, scope and acceptance criteria. Never paste parent transcripts,
chat JSON or unrelated tool logs. The controller does not read, copy or fork parent
history. Legacy `context=auto` is accepted but also omits history. Explicit `none`
is recommended for callers that may still be connected to an older MCP process.
New tasks start independent official threads; follow-ups retain only that task's
own conversation. Legacy tasks containing inherited parent history reject follow-ups:
let running work finish, then create a new task with a short brief and new request ID.
Their results and records remain available. This does not clone the native subagent UI.
Restart the MCP server to activate installed code; a new conversation alone may
reuse an existing process.

The host fixes the sandbox at install time (`read-only` by default, or official
`workspace-write`); it does **not** dynamically inherit the parent's current
approval settings. In allowlist mode, cwd is limited to configured directories;
in global mode, each task must explicitly select its existing project directory.
Official workspace-write rules still govern filesystem writes, and shared MCP
tools retain their own permissions. Interactive approval/input requests stop for
attention instead of being approved by the controller. Apps/plugins are disabled
in this initial worker runtime; connector parity is not claimed. Scope every
task to the user's authorization; do not use delegation to raise permissions.

Records are under `子代理任务/<date_time_account_model_task>/`: task input,
visible execution log, result and status metadata, with a README index. They are
local, not a guarantee that Desktop places the thread in its native subagent
panel. Controller shutdown interrupts active workers and preserves resumable
official histories. B's subscription must support the chosen model; task input and
execution consume B's own quota. Inspect failed/uncertain tasks before retrying.

### Per-profile request counter and automatic continuation

The local Unix TUI can display a persistent request counter below the composer
and create a continuation task before a gateway's per-session request limit:

```sh
apicodex counter install PROFILE --dry-run
apicodex counter install PROFILE --threshold 90 --limit 100
apicodex counter status PROFILE
apicodex counter disable PROFILE
```

Restart the TUI after installation. The native custom statusline is selected
automatically; it preserves the order of the selected snapshot-backed status
items, including model/reasoning, directory, task name and cumulative input/output
tokens, then appends `请求 23/100 · 90 次自动续聊`. Context usage follows the user's
item selection. Installation is limited to the selected isolated API profile and backs
up its configuration under `request-counter/backups/`. Other hooks and MCP
servers are preserved. The installed runtime supplies the exact approval hashes
for the two new hooks. Runtime support was verified with Codex CLI 0.171.0.

The counter records hook-visible model requests, including sampling, compaction
and harness retry attempts. Its independent SQLite file survives CLI restarts
and native diagnostic-log pruning. Existing histories are seeded from changes
in transcript token totals and marked `≈`, because historical failed requests
cannot be reconstructed exactly. The upstream remains authoritative; HTTP
retries performed below the hook layer can affect its count. The default
90/100 setting reserves ten requests of headroom.

At the threshold, the next main-thread sampling attempt waits before sending
its request. A detached worker interrupts that turn, waits for idle, and uses
the TUI's native `create_thread` tool to start `接续 · <original title>`. A Stop
hook handles the case where the threshold is reached at the end of a reply.
The new task inherits cwd, model, reasoning and permissions and receives
`接续` plus a local handoff file with recent visible context and the source
thread ID. Continuation chains retain the preceding handoff reference.

The new task runs in the TUI task list. Select it in the left sidebar to enter
it; the native background-task API keeps keyboard focus on the source. The old
footer shows the continuation target, and reopening that source cannot create
another copy. If creation has an uncertain result, the counter displays
`接续需检查`; inspect `counter status` and the task list before manually retrying.
The worker never grants approval requests. A local Codex control socket and
connected TUI task tools are required; embedded-only and remote-host sessions
are outside the automatic handoff path.

No upstream credentials, native chat databases, hidden reasoning or system
instructions are copied into the handoff. The feature adds no Python runtime
dependencies. `disable` removes its own handlers/server and leaves counters,
handoffs and backups available for inspection.

### Optional two-line usage display

[Token Tracker](https://github.com/stormzhang/token-tracker) can display colored
5-hour/week quota bars, reset countdowns, model and context usage after each
completed reply. It uses the official Codex `Stop` hook; it does not replace
the native footer or require a custom Codex binary. Its bars show **used**
percentages, whereas the native footer normally shows percentages **left**.
The hook output uses Codex's warning-message UI channel, so a warning label on
this usage display does not mean the request failed. Account credit balance is
not included in this renderer.

The Windows installation verified on this machine pins Token Tracker 0.5.7 at
commit `85a6b573bb53e8181772abd5f590e0383f1bb28a` in a separate Python environment
under `C:\tools\token-tracker\venv`. Only its rendered Codex status hook is
registered; its general setup wizard, sidebar and Claude/Kimi integrations are
not run. The command in the default `~/.codex/hooks.json` is:

```text
C:/tools/token-tracker/venv/Scripts/python.exe -X utf8 C:/tools/token-tracker/codex-statusline.py
```

`features.hooks = true` enables execution. Named account launches synchronize
the definition while keeping each account's hook trust local. Newly created
accounts can review and trust this exact command via `/hooks`; existing local
accounts were reviewed and verified during installation. Restart an already
running CLI to load the hook, then complete one reply. The renderer follows
the session transcript and its `CODEX_HOME`; it does not read login credentials
or make requests to fetch quota. Until a session has quota data, some fields
can be absent; values are snapshots from completed requests.

Installation hashes and configuration backups are recorded in
`C:\tools\token-tracker\installation.json`. To disable the display, remove
only its command handler from the default `hooks.json`, then run
`apicodex account sync --all` and restart the CLI. Preserve any other hooks.
The package is optional and adds no dependency to ordinary ApiCodex startup.

Use the existing protected conversation pool for explicit handoff. Initialize
it once if necessary with `apicodex share init`, then list target IDs and copy
one selected conversation:

```powershell
apicodex share targets
apicodex share threads --target chatgpt:PROFILE_ID
apicodex share copy --from chatgpt:SOURCE_ID --to api:TARGET_ID --thread THREAD_ID --cwd D:\work
```

`share copy` reuses visible-history cleaning and creates an independent target
thread. It retains the source conversation and supports both directions between
API and named ChatGPT profiles. Existing `share publish`/`clone` commands also
accept `--account-profile NAME`. No automatic routing, account rotation, or
live thread synchronization is added. VS Code and CPA bridging are not supported
for subscription profiles.

Current validation: official CLI 0.154.0 recognizes synthetic OAuth credentials
larger than the Windows direct-credential limit in two isolated homes, including
concurrent reads, fresh-process reads, and independent logout. Officially
rewritten ciphertext is readable; temporary test keyring entries are removed.
Automated tests also cover import preview, format rejection, encrypted rollback,
launch routing, environment cleaning, and API/ChatGPT history handoff.
On this Windows machine, two explicitly supplied OAuth exports were imported;
both accounts answered real requests (Astra/Sol), rotated their access and
refresh tokens through official Codex, and answered again in fresh processes.
A real A-to-B history copy resumed successfully with Sol and retained the source
file's hash. Official Desktop 26.908.9136.0 opened both isolated windows at once:
one reached the main interface with Sol, while the other reached the official
first-use occupation/preferences screen after an initially blank window was
closed and reopened. After the user confirmed entering Desktop and authorized
a full restart, both original process trees exited completely and new processes
opened signed-in home screens with Astra/Sol and the corresponding identities.
Other Desktop instances remained running; authentication/history hashes stayed
unchanged. Skills/rules/prompts share the default source. Plugin cache sharing
was subsequently replaced with account-local caches for browser runtime loading.
Both accounts have now completed official elevated Windows sandbox setup. The
Desktop-bundled engine reports `ready` and successfully executes a sandboxed
PowerShell command for each account; after restarting both windows, the Windows
setup prompt is gone. Setup used a process-only workspace-write override, leaving
saved permission preferences unchanged. One administrator-owned `.sandbox-bin`
directory blocked subsequent ACL refresh; its original contents were preserved,
the generated directory was recreated by the current user, and the official
helper reapplied its permissions. This was a local installation repair, not an
automatic launcher repair for future accounts. Per-account connector authorization
has not been tested. The migration helper disables apps, so its empty app list is
not valid connector evidence; a subsequent check without that override could not
retrieve the app inventory. No login page was
opened by the launcher, and default-account credentials were not read or written.
No installed launcher is
automatically updated: to review this checkout on Windows, replace `apicodex`
in the examples with `python .\apiagent.py codex`.

## Install On macOS Or Linux

Clone the repo, then run:

```bash
chmod +x install.sh
./install.sh
```

On macOS, add a desktop shortcut for the profile picker with:

```bash
./install.sh --desktop-shortcut
```

Double-click `ChatGPT 多实例.command` on the desktop. Select an API profile
to open its isolated window, or choose `0` then `1` for the ordinary official
account. Under `0`, choose `a` to add another official account and sign in
separately. Different profiles can run together; selecting an already running
profile returns to its existing window. The `Codex` menu bar item switches
between running API and named-account instances.

The shortcut uses the installed launcher and contains no repository-specific
path or credentials. The installer leaves an existing different shortcut in
place and reports how to move it aside before installing.

After that, use the commands directly:

```bash
apicodex
apiclaude
apiagent list
```

If the installer says `~/.local/bin` is not in PATH, add:

```bash
echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.zshrc
source ~/.zshrc
```

On macOS, API keys stay in the login Keychain and are passed only to the selected
official CLI through its provider environment. The isolated API profile uses
`cli_auth_credentials_store = "ephemeral"`; its previous config is preserved as
`config.before-macos-cli.toml`. Normal launches pass through your CLI arguments
without forcing embedded mode. Help/version queries do not read API keys or
start model refresh, vision workers, or MCP synchronization.

Keychain writes use stdin without attaching the helper to the terminal, so
adding or migrating a key does not ask you to type it again as “password data”.
A Keychain access error or conflicting legacy credential stops the launch and
preserves the credential instead of asking for a replacement API key. Use
`apicodex --api-add --api-profile NAME` when you explicitly want to replace one.
An older protected Keychain item may still require one macOS authorization during
its first migration. `apicodex --up` uses the official CLI's `codex update` on
macOS/Linux; Windows uses the official standalone installer.

## Install On Windows

Put this repository somewhere stable, then put these `.bat` files in a folder on
PATH, or add the repository folder to PATH:

```powershell
apiagent.bat
apicodex.bat
apiclaude.bat
apiagy.bat
```

Keep the `.bat` launchers beside `apiagent.py` and all root-level Python modules.
To update a repository installation, run `git pull --ff-only` in that repository.
For a copied installation such as `C:\tools`, also copy the updated root-level
`.py` files, including `codex_desktop_tray.py`, `codex_desktop_macos.py` and
`codex_desktop_menubar.py`, into the installation directory.
The next `apicodex --desktop` launch enables independent profile tray icons.
`apicodex --up` updates the official Codex CLI; it does not update this launcher.

Claude Code may be installed through npm or the native installer. `apiclaude`
uses the existing `claude` command on PATH first. If it is missing, or a known
npm wrapper points to a removed target or a placeholder, it checks the [official native location](https://code.claude.com/docs/en/troubleshoot-install#verify-your-path)
(`~/.local/bin/claude.exe` on Windows, `~/.local/bin/claude` elsewhere), then
npm prefixes from `NPM_CONFIG_PREFIX`, PATH, and Windows `%APPDATA%\npm`.
Both npm native binaries and older `cli.js` installations with Node.js are
supported. Recognized Windows npm targets run directly so prompt arguments stay
literal. The same lookup selects the installation for `apiclaude update`.
Custom PATH wrappers keep their existing behavior.

## Codex Usage

Run `apicodex --help` (also available as `apicodex --api-help`) to list the
launcher's commands.

Add or update a Codex API profile with the guided setup:

```bash
apicodex --api-add
```

The setup asks for the profile name, the OpenAI-compatible API base URL, and the
API key. It then calls the provider's authenticated `GET /models` endpoint,
filters out obvious non-agent endpoints such as image and embedding models,
and displays a numbered model picker:

```text
Profile name: my-provider
API base URL [https://api.openai.com/v1]: https://gateway.example/v1
API key:
Available Codex-compatible models
[1] model-a
[2] model-b
Choose default model number or name: 2
```

The discovered text models are saved to the isolated profile's `models.json`,
so they remain available in Codex's later model picker. The chosen model becomes
that profile's default. The API key is never accepted as a command-line
argument; it is read through a hidden prompt, used in memory for discovery, and
stored in the platform secure store. Normal Codex arguments such as
`apicodex --model MODEL` continue to pass through to Codex.

Guided setup uses a 60-second network timeout and retries a timeout or abruptly
closed TLS connection once without asking for the API key again. Authentication
and certificate verification errors are reported immediately.
If discovery still fails, the existing profile and stored credential are
preserved, and setup reports that the new key was not saved.

### Multiple API keys with the same conversation history

Save a second account's key inside the existing API profile:

```powershell
apicodex keys add anyrouter account-2
```

Enter the second key at the hidden prompt. The existing credential becomes
`account-1`; it stays selected and does not need to be entered again. Key values
remain in SecureStore. The profile registry contains only names and credential
references; the existing home, configuration, conversations, and Desktop data
directory stay the same.

```powershell
apicodex keys list anyrouter
apicodex --desktop --api-profile anyrouter
```

Interactive launches show the saved key names after profile selection. Press
Enter to keep the last selection, or choose another number/name. Single-key
profiles keep their existing startup flow. Exit the corresponding Desktop
instance before relaunching with a different key; selecting a key does not
replace the environment of a running client.

Non-interactive launches use the saved selection without prompting. To choose
explicitly before a script runs:

```powershell
apicodex keys use anyrouter account-2
```

`--api-add --api-profile anyrouter` updates the currently selected key and keeps
the other saved keys. Adding a name that already exists is rejected. A missing
or unreadable selected key does not fall back to another key. Switching named
keys also causes the local model catalog to be checked with the selected key.

### Optional API data location

The launcher can route individually migrated API profiles to another local
data root. The opt-in file is `~/.codex-api/api-storage.json`:

```json
{"version": 1, "root": "E:/ApiAgentData", "profiles": ["example-profile"]}
```

Listed API IDs use `<root>/profiles/<id>`, `<root>/desktop/<id>` and
`<root>/vscode/<id>`. CLI, Desktop, VS Code, conversation sharing and Claude
bridges resolve the same profile home. Unlisted profiles retain their existing
locations. The registry, account operation locks, subscription accounts,
default account homes and launcher credential store stay in their original
locations. An unavailable or redirected external root fails closed.

For a legacy API whose registered home is `.` and shares the registry directory,
`"keepRootHome": true` in the API storage file keeps its home, database,
configuration and authentication at the original root, while routing its Desktop
and VS Code data externally. Its large data subdirectories must be migrated
individually with verified compatibility junctions; the launcher does not create
them. `<root>/profiles/<id>` must still exist as a real data directory. This
option only affects selected root API profiles; other API and account routes
are unchanged, and account storage does not support this option.

This setting only switches routing; it does **not** copy data. Before enabling
an ID, stop that API instance and check bridge/vision dependencies. Copy and
verify the complete home and application data, including SQLite WAL/SHM files,
permissions and links. Retarget links inside the copied home. Keep a verified
rollback copy and compatibility paths for old absolute chat/attachment paths;
the configured external home itself must be a real directory, not a junction.
Existing worktrees need a separate Git registration check. Validate old chats,
authentication, plugins and new writes before migrating another profile.

To roll back, stop only the affected instance, preserve its new external data,
restore the original directories and compatibility paths, then remove that ID
from the routing file. Never overwrite a newer conversation with the backup.

Named ChatGPT subscription accounts require a separate explicit opt-in in
`~/.codex-api/account-storage.json`, using their registered account IDs:

```json
{"version": 1, "root": "E:/ApiAgentData", "profiles": ["chatgpt-example-account-id"]}
```

Their existing `accounts/<name>` home suffix is preserved under the new root;
Desktop data uses `<root>/desktop/<account-id>`. Account login, busy checks,
resource sharing and archiving follow these paths. API settings never opt an
account in. The default official account and unlisted accounts keep their
original locations. Before switching a Windows account, verify that its
encrypted authentication is accessible from the new physical home: Windows
credential entries are scoped to that location. Preserve the original encrypted
store and its credential entry for rollback; never export tokens to plaintext.

### Refresh Codex model catalogs

CLI, VS Code, and Desktop launches automatically check the provider's model
list when a profile uses its local `models.json` override. Successful checks
are cached for six hours in `models-refresh.json`; changing the catalog or
provider URL invalidates that cache. API keys are reused from the secure store,
without a prompt. Help, version, and profile-list commands do not refresh.

To refresh immediately, or preview the additions without changing profile files:

```powershell
apicodex models refresh --api-profile zzzcoding
apicodex models refresh --all
apicodex models refresh --api-profile zzzcoding --dry-run
```

Refresh appends newly discovered text models and uses installed Codex metadata
for their reasoning levels, context limits, and capabilities where available.
Existing model entries, their custom metadata, the default model, and
`config.toml` remain unchanged. Models missing from a provider response are
retained, since gateways can return incomplete lists. This does not guarantee
that a retained model is still supported by the provider.

Before replacement, the original catalog is saved beside it as
`models.json.backup-<timestamp>-<suffix>`. Catalog writes are atomic, concurrent
refreshes are locked, and failed discovery preserves the current catalog and
does not prevent launch. Network requests use a five-second socket timeout;
the optional local metadata probe has a five-second process timeout. Failed
checks are retried on the next launch. The explicit command returns nonzero
if any selected profile fails.

Profiles using Codex's built-in catalog or an external catalog path are skipped.
To temporarily disable startup refresh in PowerShell, set
`$env:APICODEX_AUTO_REFRESH_MODELS = "0"`; an explicit `models refresh` still runs.
An already running Desktop or VS Code Codex session needs to be closed and
reopened to load an updated catalog. A listed model still requires working
access through the selected provider.

List profiles:

```bash
apicodex --api-list
```

For GUI integrations, request the stable machine-readable contract:

```bash
apicodex --api-list --json
```

The JSON envelope has `schemaVersion` and `profiles`. Each profile exposes only
non-sensitive metadata: `id`, `instanceId`, `name`, `baseUrl`, `profileHome`,
`desktopData`, `useCustomCodexCli`, and `lastUsedAt`. It never includes API keys,
tokens, cookies, `auth.json` contents, or keyring values. Consumers should reject
unsupported schema versions and treat profile IDs as opaque validated identifiers.

ApiCodex uses the official Codex CLI by default for every existing and newly
created Profile. To opt one Profile into the local custom build, run
`apicodex --cus` (or add `--api-profile NAME`) and answer `yes`. Pressing Enter
accepts the default `no` and switches the selected Profile back to the official
CLI.

Choose a profile and start Codex:

```bash
apicodex
```

Choose a profile and open the current folder in an isolated VS Code instance:

```bash
apicodex --vscode
```

Open VS Code with a specific profile without prompting:

```bash
apicodex --vscode --api-profile muyuanpub
```

Each profile uses a separate VS Code user-data directory under
`~/.apicodex-vscode`. The Codex extension inherits that profile's `CODEX_HOME`
and API key without placing the key on the command line.

Open the official ChatGPT desktop app with an isolated Codex API profile:

```bash
apicodex --desktop
apicodex --desktop --api-profile muyuanpub
```

Desktop profiles use separate browser/app data under
`~/.apicodex-desktop/<profile>` and the same profile-scoped `CODEX_HOME` used by
the CLI and VS Code extension. By default, the launcher does not read or modify
the normal ChatGPT account-backed Codex home at `~/.codex`. The opt-in shared MCP
commands documented below read only its `config.toml`; they never copy account
authentication or conversation state. The API key is passed only in the child
process environment or login stdin and is not placed on the command line.
Codex Desktop launch supports Windows and macOS with the official app.

On macOS, the launcher discovers `ChatGPT.app` or `Codex.app` in
`~/Applications` and `/Applications`, checking the `com.openai.codex` bundle
identifier so it does not select ChatGPT Classic. `APICODEX_DESKTOP_EXE` can
also point to the `.app` bundle or its executable. API and named account
instances receive both `CODEX_HOME` and `CODEX_ELECTRON_USER_DATA_PATH`; the
latter is required by current builds to preserve the selected home during
login-shell environment loading and select independent Electron storage.
Each profile has its own window lock, so different profiles can run together
and reopening the same profile activates its existing instance. The default
official account entry uses macOS app activation to reuse its ordinary window.
Inherited parent Desktop runtime paths and Electron launch flags are cleared;
credentials remain in process environment or login stdin. Windows window-title
labeling, tray helpers and Dream Skin scripts do not run on Mac.

Mac API and named-account Desktop launches automatically enable a native menu
bar item. It shows `Codex (anyrouter)` when that node is the foreground app,
and `Codex` while another app is active. Click it to select any registered,
running instance; the current instance has a checkmark. Long names are shortened
in the menu bar and shown in full in the menu. Closing an instance removes its
entry, and closing all registered instances stops the menu helper. Selecting an
instance activates its isolated application process and brings all of that
process's windows forward. The menu's
hide action hides only this indicator; launching a node again restores it.

The helper uses macOS AppKit and the system JavaScript interpreter, without
Accessibility permission, a debugging port, or changes to the official app.
Its private `.apicodex-desktop/.menubar` records contain only display names,
paths and process identity. It receives an allowlisted environment without API
keys and validates each executable, process start time and instance lock before
offering a switch. Reopening a running node also attaches the menu to an instance
started before this update.

For the installed MSIX app, PowerShell 7 activates a short-lived `pythonw.exe`
helper in the registered package context. The helper transfers the filtered
environment over a process-local pipe and verifies the new Desktop process's
package identity, preserving `CODEX_HOME`, API credentials and profile arguments.
This applies to default accounts, named accounts and normal API Desktop launches;
unpackaged `APICODEX_DESKTOP_EXE` overrides keep the direct launch path. A package
activation failure is reported rather than retried without identity. This uses
Windows' [package-context activation utility](https://learn.microsoft.com/en-us/powershell/module/appx/invoke-commandindesktoppackage),
not a modification to the official app. Use `apicodex --desktop` (with two hyphens).
The launcher also keeps the API desktop in Codex coding mode, so the project
menu includes local folders instead of falling back to ChatGPT cloud projects.
The API profile's master key remains in this launcher's SecureStore (Windows
DPAPI or macOS Keychain). When Desktop starts, it is synchronized through stdin
into the official Codex keyring for that isolated `CODEX_HOME`; no API key is placed on the
command line or written to plaintext `auth.json`.
Mac CLI launches restore their existing memory-only authentication setting on
the next CLI start. A credential-store error stops Desktop startup and retains
the saved key. Named ChatGPT accounts reuse their own official authentication
without API-key login. Claude Desktop's Mac adaptation is separate from this
Codex support.

### Initial Desktop settings and global instructions

Enable this separately on each device. Review the official Desktop's local
permission mode first. If it uses Full Access, newly added API profiles will
start with that selection as well.

```powershell
apicodex defaults enable --account
apicodex defaults status
apicodex defaults apply NAME --dry-run
apicodex defaults apply NAME
apicodex defaults sync-agents --dry-run
apicodex defaults sync-agents
```

New API profiles receive a one-time copy of the official Desktop's font sizes,
appearance, conversation detail, context indicator and reasoning controls.
The official default effort is used when the selected model supports it.
Explicit and imported efforts take precedence. API endpoints, models, keys,
histories, projects and cached permission confirmations remain separate.
Only the local Desktop permission selector is initialized. CLI sandbox and
approval settings stay unchanged. This option uses Python 3.11+ or `tomli`
on Python 3.10.

`apply NAME` updates one existing API profile. It can extend a legacy generated
effort list from the installed CLI's matching model. Custom model catalogs keep
their own levels. Close the target Desktop before applying when possible so
that its in-memory settings cannot overwrite local changes. Reopen it to load
the settings. Existing conversations can retain their own choices.

`sync-agents` copies the official global `~/.codex/AGENTS.md` to all registered
homes, including archived API profiles and named ChatGPT accounts. New API
profiles and subsequent CLI, VS Code and Desktop launches refresh their own
copy. Changed instructions and previous settings are backed up under
`~/.codex-api/configuration-backups/`. Project instructions remain local.
`apicodex defaults disable` stops future seeding and API rule refreshes.
Existing copies and the separate named-account resource sync remain in place.

### Shared Skills And MCP Servers

Codex discovers user-wide skills from `~/.agents/skills`. Put custom skills in
that directory when they should be available to both the account-backed Codex
home and every isolated ApiCodex profile. Do not install custom skills into a
profile's managed `.system` directory.

MCP configuration normally follows `CODEX_HOME`, so isolated API profiles do
not inherit `~/.codex/config.toml` automatically. Enable an explicit managed
copy from the account config:

```powershell
apicodex shared enable --account --dry-run
apicodex shared enable --account
apicodex shared status
apicodex shared sync
apicodex shared disable
```

After enablement, every CLI, VS Code, or Desktop launch refreshes all registered
API profiles from the account config. ApiCodex copies only `[mcp_servers.*]`
tables. Runtime-owned `node_repl`, `cua_repl`, and `apicodex_*` servers remain
profile-local. If a copied server is later edited inside one API profile,
ApiCodex reports a conflict and preserves that local version instead of
overwriting it. Changed files are backed up under
`~/.codex-api/shared-mcp-backups` before atomic replacement.

### Experimental Per-Profile Vision Fallback

A text-only model, or an upstream that blocks image input, can use Gemini as a
visual perception helper without changing other profiles. Configure one or
more existing profiles through the hidden API-key prompt:

```powershell
apicodex vision setup deepseek prism
apicodex vision status
apicodex vision disable deepseek prism
```

The adapter uses `gemini-3.5-flash-lite`. Setup validates the key with a small
image before changing any profile. For each selected Codex profile, a
loopback-only Responses proxy and a local `apicodex_vision` MCP server start
automatically. You can attach images directly in the Codex input box. The proxy
removes the raw image before forwarding, computes a SHA-256 image ID, and gives
the text-only main model an `inspect_images` tool. The main model decides
whether existing visual observations are sufficient and calls Gemini only when
more visual evidence is needed. A replayed history image alone never triggers
Gemini.

Codex TPS now reads session logs for both account and API profiles. Launching
an API profile does not preserve a TPS relay or check its listening port. A
complete legacy TPS marker is removed; an owned loopback capture route is
restored from the registered API or vision route, without depending on a TPS
recovery journal. User-edited direct routes are retained. Profiles without the
marker keep their existing behavior, and the vision runtime remains independent
of the TPS monitor. Malformed configuration still reports a fixed error without
exposing values.

Visual observations are cached by the ordered image IDs, focused question,
Gemini model, and adapter prompt version. An identical inspection reuses the
local text cache without uploading the image to Gemini or calling Gemini. A
different focused question may require a new call. To deliberately bypass a matching
cache, explicitly ask the main model to inspect the original image again; the
tool exposes a `refresh` option for that user-directed case. Raw image bytes
remain only in the running worker's memory, while the persistent profile cache
contains Gemini's text observations, not copies of the images.

Every final answer from a vision-enabled Codex profile appends one of these
status lines, including turns where no image or vision tool is used:

- `视觉辅助：本轮已调用 Gemini`
- `视觉辅助：本轮未调用 Gemini（复用缓存）`
- `视觉辅助：本轮未调用 Gemini`

Claude bridges that reference the same Profile retain the earlier eager image
captioning path because they do not load the Codex Profile's MCP server.

Only the selected profiles are modified. The Gemini key and each proxy control
token are stored in the platform secure store; neither is placed in profile
JSON, TOML, process arguments, or logs. The proxy listens only on `127.0.0.1`,
requires the profile's existing bearer token before forwarding, and sends
Gemini requests with `store: false`. Images sent through an enabled profile are
therefore disclosed to Google for analysis, but prior conversation history is
not added to that Gemini request. The original image is not forwarded to the
text-only primary model.

This experimental path currently handles inline PNG, JPEG, WebP, HEIC, and HEIF
data URLs below Gemini's combined 20 MB request limit. No computer reboot is
required. Close and reopen an already-running Profile after an adapter update
so Codex reloads the local MCP tool and worker. Disabling the fallback restores
the original upstream URL, removes the Profile-owned MCP configuration, and
restores the text-only model catalog entry; the shared Gemini credential is
removed after the last enabled profile is disabled.

### Repair Missing Desktop History Images

Codex session JSONL records can retain an attached image as an embedded data
URL while the adjacent history marker still points at a short-lived
`codex-clipboard-*` file under the Windows Temp directory. If that Temp file is
removed during a restart or cleanup, Desktop can keep showing a spinner even
though the image bytes still exist in the session. Tools that render the
embedded data URL directly are not affected by the missing Temp file.

`apicodex --desktop` now checks the selected API profile before Desktop starts
and reconstructs missing, validated clipboard files. A repair failure is
reported but does not block Desktop startup. The same operation can be run
explicitly:

```powershell
# Inspect or repair one selected API profile.
apicodex --repair-images --dry-run
apicodex --repair-images --api-profile muyuanpub

# Inspect or repair every API profile. This never includes the account home.
apicodex --repair-images --all --dry-run
apicodex --repair-images --all
```

The normal account-backed Codex home is separate and always requires the
explicit `--account` flag:

```powershell
apicodex --repair-images --account --dry-run
apicodex --repair-images --account
```

On Windows, account repair at sign-in is available as a reversible opt-in. No
task is installed automatically:

```powershell
apicodex --repair-images --account --install-task
apicodex --repair-images --account --uninstall-task
```

The repair engine reads only `<CODEX_HOME>/sessions`. It does not edit session
JSONL, `auth.json`, `config.toml`, SQLite files, keyring data, or Desktop user
data. Its index contains locations and hashes only and is stored under
`%LOCALAPPDATA%\apicodex\history-images`. Restored files must be direct children
of the current Temp directory, use a `codex-clipboard-UUID` image name, and
pass MIME, extension, size, structure, and SHA-256 checks. Existing files with
different contents are preserved and reported as conflicts.

This is a launcher-side compatibility repair based on the locally verified
session schema, not a promise about an official app-server storage contract.
If a future Codex release changes that schema, unrecognized records are left
untouched. After account repair, reopen the affected task if Desktop had
already loaded its missing-image state.

### Local Conversation Sharing Pool

`apicodex share` provides a Git-like local pool for continuing selected Codex
conversations in another account or API Profile. On first use the default pool
is `%USERPROFILE%\CodexConversationPool`; it is not tied to a particular drive.
It is not a `CODEX_HOME`: it contains only portable, content-addressed
snapshots and version metadata.

On Windows the pool requires both EFS and a protected ACL that grants access
only to the current user, SYSTEM, and Administrators. Initialization stops if
either control cannot be enabled or verified; there is no plaintext fallback.
Check the operation first, then initialize it:

```powershell
apicodex share init --dry-run
apicodex share init
```

Back up the current Windows user's EFS certificate and private key after
initialization. Use `--pool E:\AnotherSecurePool` on any command to override
the configured location.

Publish a completed conversation as the first `main` version:

```powershell
# Choose the Profile and conversation interactively.
apicodex share publish antenna-notes

# Or select them explicitly.
apicodex share publish antenna-notes --api-profile relay --thread <THREAD_ID>
apicodex share publish account-task --account --thread <THREAD_ID>
```

Clone it into a target Profile. Each copy gets a new local
thread ID, loads that Profile's current configuration, and names the task with
`[shared]` by default. Before forking, ApiCodex builds a temporary target
runtime copy whose `model`, provider, and working directory come from the
target Profile; those settings are audited again in the generated rollout so
portable placeholders cannot be sent to the upstream API:

History operations select the newest locally installed Desktop/official runtime,
independently of the ordinary CLI's per-Profile custom-build setting. Legacy
history uses `thread/fork.path`. Paginated history is materialized as a new,
exclusive standalone rollout with a fresh UUID, contiguous ordinals and no
`history_base` dependency, then indexed using `thread/resume` without starting a
model turn. This preserves modern `item_completed` records, including command
and image-view cards. Every completion payload and UI item identity is read back
and checked before a successful mapping is registered. `--dry-run` reports the
selected import mode; unsupported runtimes fail before creating an import.

```powershell
apicodex share clone antenna-notes --api-profile another-profile
apicodex share clone antenna-notes --commit <COMMIT_PREFIX> --account
apicodex share clone antenna-notes --ref main --cwd D:\work\antenna
```

Mapped source and cloned tasks behave like independent working copies:

```powershell
apicodex share status --api-profile another-profile --thread <THREAD_ID>
apicodex share push --api-profile another-profile --thread <THREAD_ID>

# If main moved, a normal push is rejected. Preserve the work explicitly:
apicodex share push --api-profile another-profile --thread <THREAD_ID> `
  --new-branch experiment
```

Inspect the pool and local compatibility:

```powershell
apicodex share list
apicodex share log antenna-notes
apicodex share doctor --api-profile another-profile
```

`--json` is available for machine-readable output. Mutating commands support
`--dry-run`; it validates and reports without changing pool refs, objects,
threads, or mappings.

Snapshots preserve visible user/assistant messages, tool calls and results,
image references, and compaction summaries in their original order. They
remove hidden reasoning, `encrypted_content`, credentials, token statistics,
old permissions/sandbox/Profile settings, and injected Skill/plugin/AGENTS
context. Unknown response-item types, active or half-written turns, source
changes during capture, object hash failures, and non-fast-forward pushes are
rejected instead of being silently degraded.

Version 1 is local and manually synchronized. It does not provide in-place
pull, automatic merge, background sync, repository copies, external tool-state
copies, deletion/GC, or cross-machine transport. `thread/fork.path` is an
experimental Codex capability; `share doctor` disables cloning safely if the
installed Codex no longer exposes it. The implementation does not edit Codex
SQLite databases or overwrite existing conversations. Paginated imports create
only a newly named rollout; app-server builds its indexes. Older incomplete
copies and the original source remain available.

### Codex ↔ Claude Code conversation migration

The `apicodex share` CLI exposes every configured Claude Code node alongside
Account Codex and ApiCodex Profiles. It supports
Codex → Codex, Claude Code → Codex, Codex → Claude Code, and copies between
distinct Claude Code nodes. Every operation publishes the cleaned visible
history to the same protected local pool and creates a new target session ID;
the source transcript is never edited.

Claude Code → Codex converts visible user/assistant messages and user image
attachments into a portable Codex snapshot, then uses the target Codex
app-server to create and verify an independent thread. An interrupted Claude
turn can be recovered as a completed historical boundary so the new Codex task
can continue from the last visible prompt.

Codex → Claude Code materializes a new Claude transcript under the selected
node's shared or isolated `CLAUDE_CONFIG_DIR`. The generated transcript has a
new UUID, a validated parent chain, target cwd, target-node model metadata, and
a `custom-title`; the result includes the exact
`apiclaude --api-profile <node> --resume <session-id>` command. This path uses
Claude Code's local transcript and `--resume` contract because Claude Code does
not expose a Codex-style `thread/fork.path` API.

Cross-runtime copies preserve visible user/assistant history and user-provided
images. Runtime-specific hidden thinking, injected instructions, credentials,
usage data, and raw tool protocol records are removed. Tool effects already
present in the shared working directory remain available for the target agent
to inspect. Same-runtime Codex copies retain the richer supported Codex tool
lifecycle described above.

For an opt-in Dream Skin instance, set `APICODEX_DREAM_SKIN_SCRIPT` to the
skin launcher's PowerShell path and `APICODEX_DREAM_SKIN_PORT` to a dedicated
loopback port before running `apicodex --desktop --api-profile <profile>`.
The launcher then passes the profile-scoped `CODEX_HOME`, API key, and Desktop
data directory to the skin entry point; the key is not placed in its arguments.
The Dream Skin path waits for its own startup verification, while the default
Desktop path remains detached.

After a successful API Desktop launch, ApiCodex labels the verified main window
as `ChatGPT (Profile name)`. The account-backed Desktop remains `ChatGPT`.
Labeling matches the official executable and exact isolated Desktop data path;
failure only produces a warning and never blocks launch. The integrated Dream
Skin WPF launcher provides the unified tray menu and retains all existing skin,
profile, and instance controls.

On Windows, successful packaged Desktop launches also start a lightweight,
single-instance tray helper. When several official Desktop processes are running,
each receives its own official tray icon with its window/profile name as the
tooltip. The official process still handles its Recent menu and Exit action.
This includes the default account, named accounts, and API profiles and does not
require Dream Skin. The helper verifies package identity, executable path,
window ownership, and process creation time; it does not read credentials,
modify the official application, or terminate Desktop processes. It restores
the shared icon when only one instance remains, repairs icons after Explorer
restarts, and exits shortly after the last Desktop closes.

For already-running desktops, use `python codex_desktop_tray.py --start` from
the launcher installation directory. `--status` reports the current icons;
`--stop` stops only the helper and restores the shared official icon. Run this
helper separately from the old Dream Skin tray bridge to avoid duplicate icons.

The native callback used by this bridge was checked with Desktop 26.924.2738.0,
including four simultaneous profiles and exiting a separate test instance while
the other profiles stayed running.
When investigating a future update, test menus and Exit in a disposable Desktop
instance with an interactive Windows session. Icon registration alone does not
verify menu behavior; avoid sending synthetic tray notifications to active chats.

Run a specific profile:

```bash
apicodex --api-profile bohe resume
```

Other management commands:

```bash
apicodex --api-remove
apicodex --up
apicodex --api-help
```

`apicodex --up` updates the official Codex CLI to the latest stable release.
On Windows it downloads the standalone installer from
`https://releases.openai.com/codex/install.ps1`, with the official
`openai/codex` GitHub repository as a download fallback. The installer verifies
release checksums and keeps the existing standalone command location. Download
or installation errors return a nonzero exit code. PowerShell 7 (`pwsh`) is
preferred; Windows PowerShell is used only when `pwsh` is unavailable.

## Claude Usage

`apiclaude` accepts the same command style as `apicodex` — only the tool name
differs. The original subcommands (`add`, `list`, `current`, `remove`, `proxy`,
`run`, `vscode`, `update`, `help`) remain available as aliases.

Add or update a Claude API node:

```bash
apiclaude --api-add
```

New nodes use `http://127.0.0.1:7897` by default. The add prompt offers a
`[Y/n]` proxy choice, so pressing Enter keeps the proxy enabled. For normal
Anthropic nodes, the launcher sets both `HTTP_PROXY` and `HTTPS_PROXY` in the
Claude CLI or VS Code child environment. For Codex bridge nodes, the same
setting controls the upstream connection in the local authentication shim and
does not proxy the loopback Claude-to-CPA connection.

Choose a saved node and enable or disable its proxy at any time:

```bash
apiclaude --proxy
apiclaude --proxy --api-profile anyrouter
```

Disabling a proxy preserves its configured URL for the next enable action and
removes inherited `HTTP_PROXY` / `HTTPS_PROXY` values from the launched child.
Existing nodes without proxy settings are migrated once to the enabled default
when ApiClaude next loads its node registry.

New nodes default to an isolated per-node config directory: Claude Code runs
with `CLAUDE_CONFIG_DIR` pointing at `~/.apiclaude/nodes/<slug>`, so sessions,
project history, and settings do not mix between nodes or with the normal
account state in `~/.claude`. Nodes saved by older versions keep the legacy
shared behavior until switched.

Legacy shared mode also shares the account's saved `/model` choice and login
metadata. API authentication still takes precedence, but a node with
no forced CLI model will follow model changes made in the account CLI. Check
`apiclaude mode NAME` before assuming an older node is isolated.
To separate an existing node while retaining history, copy and verify its
transcripts and related files before switching; do not copy account credentials
or the entire account configuration. Shared transcripts may lack provider tags,
so an exact historical split by API node is not always possible.

When an isolated Claude CLI is launched from the OS user home itself (for
example `C:\Users\SFM`), ApiClaude defaults to `--setting-sources user`. Otherwise
Claude also reads the account's `.claude/settings.json` as project settings,
which can override the isolated node's saved model. Other working directories
keep normal project/local settings. An explicit `--setting-sources` takes
precedence if you intentionally use the user home as a project.

Show or switch a node's mode at any time:

```bash
apiclaude mode NAME            # show current mode
apiclaude mode NAME isolated   # node-scoped CLAUDE_CONFIG_DIR
apiclaude mode NAME shared     # default ~/.claude (legacy behavior)
```

Switching modes only changes which config directory is used on the next
launch; nothing is moved or deleted. A node switched to isolated for the first
time starts with a fresh directory (Claude Code will re-run onboarding and
trust prompts there), while existing history stays in `~/.claude`. Switching
back to shared leaves the isolated directory in place for later use. Removing
a node archives its isolated directory under `~/.apiclaude/archived-nodes`.

The isolated directory follows the node name, not the base URL or token, so
editing a node's credentials — or changing the upstream behind a local proxy —
never affects its local workspace.

### Multiple API keys with the same Claude history

Native Claude nodes support the same startup key picker as Codex profiles.
To reuse keys already saved in a Codex profile:

```powershell
apiclaude keys import-codex anyrouter anyrouter --dry-run
apiclaude keys import-codex anyrouter anyrouter
apiclaude keys list anyrouter
```

The first name is the Claude node, the second is the Codex profile. Importing
copies the saved keys into independent encrypted Claude credentials without
asking for them again. Codex and Claude remember their choices independently;
changing or removing a key in one tool does not invalidate the other tool's
copy. A matching existing Claude key is retained, and the current selection,
node settings, and conversation directories stay the same. Repeating the same
import makes no changes. Conflicting named keys are rejected; an unmatched
previous single key is retained as `previous-key` rather than overwritten.

You can also add a key at a hidden prompt or preselect one for a script:

```powershell
apiclaude keys add anyrouter account-3
apiclaude keys use anyrouter account-2
apiclaude --api-profile anyrouter
apiclaude --desktop --api-profile anyrouter
```

Interactive CLI, VS Code, and stopped Desktop launches show the saved key
names after node selection. Enter keeps the last choice; non-interactive
launches use it without prompting. Exit and relaunch that node's client to
apply a different key. An already running Desktop stays running with its
existing key. Missing or unreadable selected keys do not fall back to another
key. Updating a multi-key node through `--api-add` with the existing base URL
replaces only its selected key. Codex/CPA bridge nodes continue to use their referenced Codex
profile's credentials; the Claude key commands apply to native API nodes.

### Shared Claude MCP Servers

Claude Code stores user-scoped MCP definitions in `~/.claude.json`. Shared-mode
ApiClaude nodes already read that file directly, while isolated nodes use their
own `.claude.json`. Enable managed synchronization so both modes receive the
same user MCP servers:

```powershell
apiclaude shared enable --account --dry-run
apiclaude shared enable --account
apiclaude shared status
apiclaude shared sync
apiclaude shared disable
```

The explicit `--account` flag authorizes the initial read of the account user
configuration. ApiClaude copies only `mcpServers`; account identity, sessions,
projects, cached state, and credentials outside MCP definitions are never
copied. Existing isolated CLI nodes are updated immediately, and future node,
VS Code, bridge, and Desktop launches refresh the managed copies automatically.
Locally edited definitions win on a name conflict. Changed files are backed up
under `~/.apiclaude/shared-mcp-backups` before atomic replacement.

This machine registers `SDW_Search` in both the ApiCodex account MCP source and
the Claude user MCP source. Its Codex definition is synchronized to every
ApiCodex profile, and its Claude definition is synchronized to every isolated
ApiClaude node.

### Shared Claude instructions and skills

An isolated node reads `CLAUDE.md` and `skills/` from its own config directory,
not from `~/.claude`, so a new node starts with neither. Sharing them is a
separate opt-in on top of MCP sharing:

```powershell
apiclaude shared enable --account --instructions --skills --dry-run
apiclaude shared enable --account --instructions --skills
apiclaude shared enable --account --all      # MCP, instructions and skills
apiclaude shared status
apiclaude shared sync
apiclaude shared disable --instructions --skills
```

`shared enable --account` and `shared disable` without a component flag keep
their original meaning and change MCP sharing only. `shared sync` and
`shared status` cover every enabled component and take no component flag.

- **Instructions.** `~/.claude/CLAUDE.md` is copied byte for byte into each
  isolated node. Edit the account file; the copies follow on the next launch of
  any node. A node copy that was edited in place is kept and reported as a
  conflict, and launching that node prints a warning, because it no longer
  follows the account file. Replaced copies are backed up under
  `~/.apiclaude/shared-files-backups`.
- **Skills.** Each directory in `~/.claude/skills` that contains a `SKILL.md`
  becomes a directory link (a junction on Windows, a symlink elsewhere) inside
  the node's `skills/`, pointing at the directory that really holds the skill.
  The node therefore always reads the current version and nothing is copied. A
  skill directory or link that already exists in a node and was not created by
  ApiClaude is kept and reported as a conflict; move it away to let the account
  version take its place.
- **Removal.** `disable`, and skills deleted from the account, remove only the
  copies and links that ApiClaude created and that are unchanged since. Links
  are removed as links; the directory a link points at is never touched.
- **Failures.** A missing `~/.claude/CLAUDE.md` or `~/.claude/skills` produces a
  warning and leaves node content as it is. If refreshing instructions or
  skills fails during a launch, Claude still starts with what the node already
  has. A failed MCP refresh still stops the launch, as before.

Sharing state is stored in `~/.apiclaude/shared-files.json`, separate from
`shared-mcp.json`. Shared-mode nodes already read `~/.claude` directly and are
not touched. The Claude Code VS Code extension and `apiclaude --desktop` use the
same node config directory, so they see the same instructions and skills.

### Experimental Codex Profile bridge

The CLI prototype can expose an existing `apicodex` API Profile to Claude Code
through a short-lived local Anthropic Messages-compatible bridge:

```bash
apiclaude bridge muyuan \
  --cpa-exe "F:/path/to/cli-proxy-api.exe" \
  --proxy-url "http://127.0.0.1:7897"
apiclaude --api-profile codex-muyuan
```

The first command creates an isolated Claude node that references the Codex
Profile; it does not copy its API key. At launch, `apiclaude` reads the key from
the existing platform secure credential store, starts CPA and a minimal in-memory
authentication shim bound only to `127.0.0.1`, and keeps them alive for the
Claude Code process. CPA performs the Anthropic Messages → OpenAI Responses
translation. The shim injects the upstream key without placing it in CPA's
temporary YAML configuration. The Profile's model is detected from its
`config.toml`. The node name, model, CPA executable, and optional upstream proxy
can be selected explicitly:

```bash
apiclaude bridge anyrouter --name gpt-shell --model gpt-5.6-sol \
  --cpa-exe "F:/path/to/cli-proxy-api.exe"
apiclaude --api-profile gpt-shell
```

Bridge nodes also default to the local proxy. Pass `--proxy-url direct` to
create or update one with the proxy disabled, or use `apiclaude --proxy`
afterward.

New bridge nodes use CPA. Existing bridge nodes without a `gateway` field retain
the previous LiteLLM path for compatibility; recreating them with
`apiclaude bridge` switches them to CPA. The prototype supports Claude Code's
streamed Messages and tool-use flow against an OpenAI-compatible Responses
endpoint. `--vscode` is rejected because an editor session needs a separately
managed persistent bridge lifecycle. Protocol translation can still behave
differently from a native Anthropic model, particularly for extended thinking
and newly introduced beta features.

### Claude Desktop native upstream and 3P bridge

Current Claude Desktop releases can use an officially supported third-party
inference gateway without an Anthropic account login. `apiclaude --desktop`
accepts both ordinary Claude API nodes created by `apiclaude --api-add` and
CPA-backed Codex bridge nodes:

```bash
apiclaude --desktop
apiclaude --desktop --api-profile anyrouter
apiclaude --desktop --api-profile codex-muyuan
```

For an ordinary node, the worker starts a loopback-only authenticated proxy and
forwards Anthropic Messages requests directly to that node's upstream. It does
not start CPA and does not convert requests to OpenAI Responses. `/v1/messages`,
streaming SSE, `/v1/messages/count_tokens`, `/v1/models`, and
`GET /v1/models/{id}` are supported. SSE events are flushed incrementally. The
configured node proxy setting is honored.

For a Codex bridge node, the existing CPA Messages-to-Responses translation is
unchanged. The normal command starts a hidden worker, assigns a free loopback
port, writes the node-local 3P configuration, and returns after the selected
gateway and Claude main process are both ready. The worker exits automatically
when that Claude window closes. Claude normally hides to the tray on the window
close action; the node worker detects that its main window stayed hidden, exits
the owned Desktop process, and then removes the matching gateway. No PowerShell
or bridge console remains visible. Use a fixed port only for diagnostics:

```bash
apiclaude --desktop --api-profile codex-muyuan --desktop-port 18765
```

Ordinary nodes discover their `claude-*` model IDs from `/v1/models` when the
Desktop worker starts. Discovery is bounded, preserves upstream order, removes
duplicates, and fails closed when the endpoint is unavailable or returns no
Claude model. Native nodes default to the 1M-context variant. Inspect the last
result, set an explicit model list, opt a node out of 1M, or restore automatic
discovery with:

```bash
apiclaude desktop-models anyrouter
apiclaude desktop-models anyrouter claude-sonnet-5 claude-haiku-4-5
apiclaude desktop-models anyrouter --1m
apiclaude desktop-models anyrouter --standard
apiclaude desktop-models anyrouter --auto
```

An explicit list skips discovery. Native models use identity routes, so Desktop
sends the selected `claude-*` ID unchanged; the GPT compatibility alias is not
added to ordinary nodes. A manual override is useful when an Anthropic-compatible
gateway implements Messages but does not expose `/v1/models`. Native nodes use
1M context by default: every configured model advertises `supports1m`, and the
first model also advertises `prefer1m`. For Messages and token-count requests,
the local proxy strips a trailing `[1m]` model suffix and merges Anthropic's 1M
beta header before forwarding upstream. `--standard` persists an explicit
opt-out and leaves request bodies and beta headers unchanged; `--1m` restores
the default. These flags do not change the model list and can also be combined
with an explicit list or `--auto`. Codex/CPA bridge nodes use standard context;
`desktop-models NODE --1m` is rejected because CPA does not implement this
Anthropic request variant.

Claude Code uses its saved model choice by default on native nodes. In 1M
context mode, ApiClaude provides family aliases from the configured and
discovered model lists and upgrades an explicit `--model` to its `[1m]` variant.
ApiClaude also supplies `--autocompact auto` unless the command already
specifies `--autocompact`. For example:

```bash
apiclaude --api-profile anyrouter --resume SESSION_ID
apiclaude --api-profile anyrouter --model claude-fable-5-1 --resume SESSION_ID
apiclaude --api-profile anyrouter --autocompact 180k --resume SESSION_ID
```

To force a launcher-selected default in 1M context mode, set
`"cli_force_default_model": true` on the node under `nodes` in
`~/.apiclaude_config.json`. ApiClaude takes the first configured Desktop model,
the first discovered model, or the node's model field, in that order, and falls
back to `opus[1m]`. An explicit `--model` takes precedence.

A CPA bridge node can also expose upstream Claude models by their native IDs.
Repeat `--desktop-model` when creating or updating the node:

```bash
apiclaude bridge prism --name codex-prism \
  --cpa-exe "C:/path/to/cli-proxy-api.exe" \
  --desktop-model claude-sonnet-5 \
  --desktop-model claude-sonnet-4-6 \
  --desktop-model claude-haiku-4-5
```

The Desktop gateway keeps the compatibility `claude-fable-5` route for the
node's primary GPT model and adds each requested native model as an identity
mapping. The first configured model for each Anthropic family is the family
default in Desktop. Model IDs are metadata only; the worker still loads the
upstream credential from the referenced Codex Profile at runtime.

Claude Code disables its Anthropic-hosted `WebSearch` implementation when the
inference provider is `gateway`. Both ordinary and CPA-backed Desktop nodes
therefore receive the same node-scoped `CLAUDE_CONFIG_DIR` used by that node's
CLI and VS Code launches, with a bundled, dependency-free `apiclaude-web` MCP
server. It exposes:

- `web_search`, which first asks the referenced Codex Profile's Responses
  endpoint to run its hosted `web_search` tool. A response counts as hosted
  search only when it contains a real `web_search_call`; unsupported routes,
  transport failures, and compatibility gateways that silently return an
  ordinary message fall back to Bing's public RSS search response.
- `get_weather`, backed by Open-Meteo geocoding and daily forecasts.

On CPA-backed nodes, the hosted search request bypasses CPA's Responses tool
conversion and uses a separate random token against the same in-memory loopback
authentication shim; the MCP process never receives the upstream API key. The
search token, shim address, and upstream model are inherited through the Claude
process environment and are not written to `.claude.json`. Ordinary native
nodes do not have a Responses search channel, so `web_search` uses the Bing RSS
fallback while `get_weather` remains available. The CPA bridge also repairs two known
Responses compatibility differences for native Claude models exposed by
OpenAI-compatible gateways: shortened MCP function names are restored only when
they map unambiguously to one declared tool, and CPA tool-result content-block
arrays are flattened to the Responses function-output string expected by the
upstream. Ambiguous tool names and ordinary function outputs are left unchanged.

Each bridge node keeps a compatibility root at
`~/.apiclaude-desktop/nodes/<node-slug>`. Claude Desktop 1.44121.4 and newer
resolve their effective user data and 3P configuration through the node-private
`.desktop-localappdata\Claude-3p` directory. Runtime state preserves the
compatibility root as `userDataDir` and reports the directory actually used by
current builds as `effectiveUserDataDir`; startup output displays the latter.
The gateway configuration is mirrored into both locations for older Desktop
releases. Desktop configuration, Recents, ordinary chat databases, logs, Cowork
files, local gateway token, MCP processes, and window state remain independent.
Desktop Code/Cowork transcripts are different: they use the node's canonical
Claude Code home, matching `apiclaude` and `apiclaude --vscode`. An isolated
node shares `~/.apiclaude/nodes/<slug>` across those three clients; a shared node
uses the normal `~/.claude` session home by design. Claude Code `/resume` can
therefore find Desktop Code/Cowork sessions for the same node without a manual
environment override. Ordinary Desktop chat records are not Claude Code JSONL
sessions and do not appear in that picker.

On the first Desktop start after upgrading, valid UUID-named JSONL transcripts
from the former node-private `claude-code-config/projects` directory are copied
into the canonical home. Existing identical files are left alone, conflicting
same-ID files abort startup without overwriting either copy, while a canonical
copy that only appended to the complete legacy transcript is recognized as the
same migrated session. The legacy source remains available for rollback.
Different nodes can run concurrently on
different ports. Starting the same node again reports the existing PID and does
not create a second process against the same Desktop data directory.

Manage the workers without finding processes manually:

```bash
apiclaude --desktop-status
apiclaude --desktop-status --api-profile codex-muyuan
apiclaude --desktop-stop --api-profile codex-muyuan
apiclaude --desktop-foreground --api-profile codex-muyuan
```

Foreground mode keeps lifecycle output in the terminal for troubleshooting.
Normal worker logs are stored under the node's `.apiclaude-runtime` directory
and contain no API keys. The current signed Windows MSIX package is required:
the launcher invokes its main executable directly with `--user-data-dir` before
Electron's single-instance lock and supplies the node-private `LOCALAPPDATA` for
3P configuration discovery. Shell activation and legacy EXE fallback are
deliberately not used because they cannot guarantee profile isolation.

The upstream API key remains in the ordinary Claude node or referenced Codex
Profile `SecureStore` and is loaded only inside the hidden worker. It is never
written to a command line, Desktop configuration, CPA YAML, runtime state, or
log. The random per-node loopback token is not an upstream credential:
Desktop's static Gateway mode requires it in the node-local config, and CPA
needs it in its short-lived YAML. The whole node directory is protected by a
non-inherited ACL for the current user, Windows SYSTEM, and administrators. The
local token can be regenerated or inspected for diagnostics through
`apiclaude desktop-token NODE`.

Claude Desktop validates Gateway model routes against its Anthropic model
catalog. The Desktop bridge therefore advertises the recognized local route
`claude-fable-5`; CPA force-maps that route to the bridge node's actual GPT
model. The display name should identify the actual GPT model. This compatibility
alias is Desktop-only and does not change the regular Claude Code bridge route.

Desktop third-party inference is an official Claude Desktop feature. Native
ordinary nodes are limited to Anthropic Messages-compatible `claude-*` models;
GLM, GPT, and other non-Claude routes continue to require a Codex bridge node.
Using a non-Anthropic model through CPA remains an experimental protocol
translation and is not supported by Anthropic. Each worker serves one node-local
gateway and its configured model routes for the lifetime of the corresponding
Desktop process.

On first launch, a bridge node adds a node-local
`skillOverrides.claude-api = "user-invocable-only"` default when that skill has
no explicit override. This prevents a non-Anthropic model from automatically
loading Claude Code's large bundled Anthropic API reference for simple
model-identification questions. `/claude-api` remains available for explicit
use, existing settings and explicit skill choices are preserved, and regular
Claude nodes are not changed.

Some Codex Profile gateways reject generic HTTP clients even when the API key
is valid. Bridge requests therefore use the transparent Codex-compatible
identity `codex_cli_rs/apiclaude-bridge` with originator
`apiclaude_codex_bridge`; they do not claim to be an official Codex build.
Only use this mode with gateways whose terms allow compatible third-party
clients.

Choose a node and start Claude Code:

```bash
apiclaude
```

Start a specific node without prompting, with any Claude Code arguments:

```bash
apiclaude --api-profile mysub2api
apiclaude --api-profile mysub2api resume
```

Pass Claude Code arguments after `apiclaude`:

```bash
apiclaude --yolo
apiclaude --permission-mode bypassPermissions
apiclaude resume
apiclaude -c
```

`apiclaude --yolo` is a shortcut for
`apiclaude --permission-mode bypassPermissions`, matching the convenience of
`apicodex --yolo`. It can also be combined with `--api-profile` and other
Claude Code arguments.

Other management commands:

```bash
apiclaude --api-list
apiclaude --api-list --json
apiclaude --api-remove
apiclaude --up
apiclaude update --check
apiclaude --api-help
apiclaude current
```

`--api-list --json` emits schema-versioned, non-sensitive node metadata,
including the node mode, config directory, VS Code user-data directory, and
`lastUsedAt`. It never includes tokens or credential-store identifiers.

Open VS Code with a node-scoped user-data directory:

```bash
apiclaude --vscode
apiclaude --vscode --api-profile mysub2api
```

The selected node's API endpoint and token are passed only through the VS Code
child-process environment. Isolated nodes also receive their
`CLAUDE_CONFIG_DIR`; shared nodes continue to use `~/.claude`. If a VS Code
process for that node is already running when its token changes, close all
windows for the node and reopen it so the new child environment takes effect.

`apiclaude --up` and `apiclaude update` have the same behavior. For a global npm
installation, they stage `@anthropic-ai/claude-code@latest` with its platform
dependency, check that `claude --version` matches the npm package, and then
activate and verify the installation. If activation fails, the launcher restores
the previous installation. Claude Code sessions started by `apiclaude` from an
npm installation have background auto-updates disabled. For a native
installation, `apiclaude update` runs the official `claude update` and checks the
result with `claude --version`. Use `apiclaude update --check` after a manual
update to verify the current installation without installing anything. These
commands do not load API node credentials or configuration.

On Windows, run `.\install-claude-command.ps1` after installing the current
`apiagent.py` in `%APPDATA%\npm` to give `claude update` the same verified update
behavior as the `apiclaude` commands. Reopen your terminal after setup. The
installer provides entry points for PowerShell, CMD, and Git Bash. Other
`claude` arguments continue to go directly to the resolved Claude CLI.

Run Claude Code with the current node without selecting again:

```bash
apiclaude run --version
```

## Shared Entry

`apiagent` forwards to either tool:

```bash
apiagent list
apiagent codex --api-list
apiagent codex --api-profile bohe resume
apiagent claude add
apiagent claude resume
```

## Hidden Character Guard

Both Codex API keys and Claude tokens are cleaned for common invisible prefix
characters such as UTF-8 BOM (`U+FEFF`) and zero-width characters before they are
saved or passed to the underlying CLI.

## Credential Storage

- On Windows, encryption is bound to the current user through DPAPI. On macOS,
  credentials are stored as generic passwords in the user's login Keychain.
  ApiAgent v2 Keychain items allow non-interactive access within the logged-in
  user session, so replacing or updating the Python interpreter does not trigger
  repeated password dialogs. No application-specific master password is required.
- Existing macOS v1 Keychain items are copied to v2 on first use, read back for
  exact verification, and then removed. That one-time read may require a final
  Keychain confirmation; subsequent loads use v2 without prompting. If both
  versions exist with different values, ApiAgent rejects the conflict instead of
  silently sending an ambiguous credential. Node listings never read values.
- Existing plaintext Claude `token` fields and Codex `auth.json` API keys are
  migrated on the first `apiclaude` or `apicodex` load.
- Migration writes and reads back the encrypted value before removing plaintext
  from configuration files.
- Normal account login state under `~/.codex` and `~/.claude` is not changed.
- `apicodex` disables ChatGPT-hosted apps/plugins for API profiles so the CLI
  does not attempt unavailable `codex_apps` host authentication. This does not
  affect ordinary `codex` account sessions.
- Python CLI secure credential storage is supported on Windows and macOS. A
  Linux secure backend is not implemented yet.
