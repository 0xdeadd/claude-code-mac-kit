# claude-code-mac-kit

Two small tools for running Claude Code on a Mac across its updates.

1. **mac-hands**: lets any Claude Code session see and control the Mac
   (screenshot, click, type, AppleScript) through one macOS permission grant
   that does not depend on Claude Code's own binary.
2. **cr**: restarts background sessions onto the newest installed version,
   keeping each conversation, and can do it automatically.

Unofficial. Not affiliated with Anthropic. macOS only.

## The problem

**Permissions.** On my Mac, screen capture and System Events AppleScript kept
failing from Claude Code sessions ("not allowed assistive access") after I had
already granted the permissions, and I had to grant them again.

What I observed:

- Claude Code installs each release at a new path
  (`~/.local/share/claude/versions/2.1.334`, then `2.1.335`, and so on).
- My Screen Recording list in System Settings had separate entries named
  `2.1.281`, `2.1.316`, `2.1.325` and `2.1.334`.

What I think is going on, not proven: macOS ties a privacy grant to the
program that asks, so each release looked like a new program and the earlier
grant stopped applying. I have not checked this against the TCC database.

What points the other way: recent releases run background sessions under a
signed wrapper, `~/.local/share/claude/ClaudeCode.app`. A grant I gave that
app did work once the session was restarted, and it may well survive updates.
I have not yet watched it go through one. So the breakage may already be
fixed upstream, and some of what I hit may have been a session that simply
needed a restart to pick up a new grant.

mac-hands sidesteps the question: one grant, held by a file that never
changes, shared by every session and tool.

**Versions.** A running session keeps the version it started with. With
background sessions (`claude agents`), sessions live for days, so they drift
behind and the "Update installed, restart to update" line never goes away.
This part I verified: sessions on 2.1.334 and 2.1.335 kept running after
2.1.336 was installed.

## How it works

**mac-hands** is a tiny local HTTP service run by launchd from a copy of `uv`
at `~/.local/share/mac-hands/mac-hands`. That file never changes, so macOS
keeps its grants. Sessions call it with the `hands` command. The service
listens on 127.0.0.1 only and requires a token stored in
`~/.config/mac-hands/token` (mode 600).

**cr** finds each background session, reads which Claude Code binary its
process is running, and for stale ones runs `claude stop <id>` followed by
`claude --bg --resume <session id>`. The session comes back on the current
version with the same id, name and conversation.

## Install

Needs [uv](https://docs.astral.sh/uv/) and Claude Code.

```sh
git clone https://github.com/0xdeadd/claude-code-mac-kit.git
cd claude-code-mac-kit
./install.sh            # or: ./install.sh --no-auto
```

Then grant the permissions once (the installer prints these steps):

1. `hands request`
2. System Settings > Privacy & Security: switch on **mac-hands** under
   **Accessibility** and under **Screen & System Audio Recording**.
3. `launchctl kickstart -k gui/$(id -u)/com.claude-code-mac-kit.hands`
4. `hands check` should report both as `true`.

Keep the cloned folder where it is; the service runs the code from it. If you
move it, run `./install.sh` again.

## hands

```
hands check                 are both grants on?
hands request               ask macOS for the grants
hands shot [path]           screenshot of the main display (default ~/.cache/mac-hands/shot.png)
hands click X Y [right] [N] click; N is the click count
hands move X Y
hands drag X Y TOX TOY
hands scroll DY [X Y]       positive is up
hands type "text"
hands key cmd+shift+4       one key with modifiers
hands osa 'applescript'     run AppleScript with the helper's grants
```

Screenshots are scaled to screen points, so a pixel position in the image is
the coordinate to click.

Tell Claude Code about it in your `~/.claude/CLAUDE.md`, for example:

```
To see or control this Mac, use the `hands` command (hands shot, hands click
X Y, hands type, hands key, hands osa). Do not run System Events AppleScript
or screencapture directly, and do not ask me to grant permissions to Claude
Code itself.
```

## cr

```
cr                  list sessions and the version each one runs
cr all              restart every idle session on an old version
cr all --settle N   same, but skip sessions used in the last N minutes
cr <id|name part>   restart one session
cr --wait <id>      wait until that session is idle, then restart it
```

`cr all` never touches a session that is in the middle of a turn. The
installer's automatic run is `cr all --settle 20` every 30 minutes, so it also
leaves alone anything you used in the last 20 minutes. Activity is logged to
`~/Library/Logs/cr.log`.

Not covered: the agent view itself (`claude agents`) is its own process. Quit
it and start it again to update it.

## Security: read this before installing

- **mac-hands can do anything you can do at the keyboard.** Any process running
  as your user that can read `~/.config/mac-hands/token` can click, type, take
  screenshots and run AppleScript on your Mac. That is the point of the tool,
  and it is also the risk. Do not install it on a shared account.
- It gives every Claude Code session that ability, including ones running
  with permission prompts turned off. Decide whether you want that.
- The service binds to 127.0.0.1 and is not reachable from the network.
- Screenshots are written to `~/.cache/mac-hands/` unencrypted.
- It does not type into secure input fields any differently from a keyboard;
  keep passwords out of it.

## Caveats

- **cr depends on Claude Code internals** that are not documented: the output
  of `claude agents --json`, `claude stop`, and `claude --bg --resume`. Tested
  on Claude Code 2.1.334 to 2.1.336 on macOS. An update can break it.
- Restarting a session ends any background commands that session still had
  running.
- mac-hands captures the main display only.
- Never replace `~/.local/share/mac-hands/mac-hands` after granting; macOS
  will treat the new file as a new program. Editing `server.py` is fine,
  restart the service afterwards.

## Uninstall

```sh
./uninstall.sh
```

Then remove **mac-hands** from the two lists in System Settings.

## License

MIT
