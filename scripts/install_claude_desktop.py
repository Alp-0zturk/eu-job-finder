#!/usr/bin/env python3
"""
install_claude_desktop.py - register the job finder with Claude Desktop.

Claude Code plugins do not run in the Claude Desktop chat app, but MCP servers
do. This adds an `eu-job-finder` entry to Claude Desktop's config so you can
attach your CV in a normal conversation and ask for matching jobs.

    python3 -I install_claude_desktop.py              # show what it would do
    python3 -I install_claude_desktop.py --apply      # write it
    python3 -I install_claude_desktop.py --remove     # take it out again

Only the `mcpServers` section is touched; every other setting is preserved, and
a timestamped backup is written first. Restart Claude Desktop afterwards.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
SERVER_SCRIPT = HERE / "mcp_server.py"
SERVER_KEY = "eu-job-finder"

CONFIG_PATHS = {
    "darwin": Path.home() / "Library" / "Application Support" / "Claude" / "claude_desktop_config.json",
    "win32": Path(os.environ.get("APPDATA", Path.home())) / "Claude" / "claude_desktop_config.json",
    "linux": Path.home() / ".config" / "Claude" / "claude_desktop_config.json",
}


def config_path():
    return CONFIG_PATHS.get(sys.platform, CONFIG_PATHS["linux"])


def entry(python_exe, output_path):
    env = {}
    if output_path:
        env["EU_JOB_FINDER_OUTPUT"] = str(Path(output_path).expanduser())
    item = {"command": python_exe, "args": ["-I", str(SERVER_SCRIPT)]}
    if env:
        item["env"] = env
    return item


def main(argv=None):
    p = argparse.ArgumentParser(
        description="Register the job finder with Claude Desktop as an MCP server.")
    p.add_argument("--apply", action="store_true", help="write the change")
    p.add_argument("--remove", action="store_true", help="remove the entry")
    p.add_argument("--python", default=sys.executable,
                   help="interpreter Claude Desktop should launch (default: this one)")
    p.add_argument("--output",
                   help="where find_jobs should write apply.txt "
                        "(default: ~/Desktop/apply.txt)")
    p.add_argument("--config", help="override the config file location")
    args = p.parse_args(argv)

    cfg_path = Path(args.config).expanduser() if args.config else config_path()

    if not SERVER_SCRIPT.exists():
        sys.exit(f"ERROR: {SERVER_SCRIPT} is missing.")

    data = {}
    if cfg_path.exists():
        try:
            data = json.loads(cfg_path.read_text() or "{}")
        except json.JSONDecodeError as exc:
            sys.exit(f"ERROR: {cfg_path} is not valid JSON ({exc}). "
                     "Fix or move it, then re-run.")
    if not isinstance(data, dict):
        sys.exit(f"ERROR: unexpected structure in {cfg_path}.")

    servers = data.get("mcpServers")
    if servers is None:
        servers = {}
    elif not isinstance(servers, dict):
        sys.exit("ERROR: the existing 'mcpServers' value is not an object.")

    others = sorted(k for k in servers if k != SERVER_KEY)

    if args.remove:
        if SERVER_KEY not in servers:
            print(f"'{SERVER_KEY}' is not in {cfg_path}. Nothing to do.")
            return 0
        new_servers = {k: v for k, v in servers.items() if k != SERVER_KEY}
        action = f"remove '{SERVER_KEY}'"
    else:
        new_servers = dict(servers)
        new_servers[SERVER_KEY] = entry(args.python, args.output)
        action = (f"{'replace' if SERVER_KEY in servers else 'add'} '{SERVER_KEY}'")

    print(f"config file : {cfg_path}"
          f"{'' if cfg_path.exists() else '  (will be created)'}")
    print(f"action      : {action}")
    print(f"preserved   : {len(others)} other MCP server(s)"
          + (f" ({', '.join(others)})" if others else "")
          + f", plus every non-MCP setting")
    if not args.remove:
        print(f"interpreter : {args.python}")
        print(f"apply.txt   : {args.output or '~/Desktop/apply.txt'}")
        print()
        print("entry to be written:")
        print(json.dumps({SERVER_KEY: new_servers[SERVER_KEY]}, indent=2))

    if not args.apply and not args.remove:
        print()
        print("This was a preview. Re-run with --apply to write it.")
        return 0

    if cfg_path.exists():
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        backup = cfg_path.with_name(f"{cfg_path.name}.backup-{stamp}")
        shutil.copy2(cfg_path, backup)
        print(f"\nbacked up   : {backup}")

    data["mcpServers"] = new_servers
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, indent=2) + "\n"
    json.loads(text)  # never write something Claude Desktop cannot parse
    cfg_path.write_text(text)
    try:
        os.chmod(cfg_path, 0o600)
    except OSError:
        pass

    print(f"written     : {cfg_path}")
    print()
    print("Now quit Claude Desktop completely and reopen it.")
    if not args.remove:
        print("Then, in a new conversation: attach your CV and ask for matching jobs.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
