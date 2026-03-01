#!/usr/bin/env python3
"""CLI for tg-sync."""

import argparse
import sys
import os
from pathlib import Path


def ensure_venv():
    """Ensure venv exists and is activated."""
    venv_path = Path.cwd() / ".venv"
    if not venv_path.exists():
        print("Creating virtual environment...")
        import venv
        venv.create(venv_path, with_pip=True)
        print("Installing dependencies...")
        import subprocess
        pip = venv_path / "bin" / "pip"
        subprocess.run([str(pip), "install", "-e", "."], check=True)
        print("Done!")


def main():
    parser = argparse.ArgumentParser(prog="tg-sync", description="Telegram message sync")
    subparsers = parser.add_subparsers(dest="command", help="Commands")

    subparsers.add_parser("setup", help="Login to Telegram")
    
    sync_parser = subparsers.add_parser("sync", help="Sync messages")
    sync_parser.add_argument("--recent", action="store_true", help="Sync last 7 days")
    sync_parser.add_argument("--channel", type=int, help="Sync specific channel ID")
    sync_parser.add_argument("--full", action="store_true", help="Full sync from 2024-01-01")
    
    subparsers.add_parser("web", help="Start web UI")
    subparsers.add_parser("status", help="Show sync status")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return

    ensure_venv()

    # Activate venv
    venv_path = Path.cwd() / ".venv"
    if venv_path.exists():
        os.environ["PATH"] = f"{venv_path / 'bin'}:{os.environ.get('PATH', '')}"

    if args.command == "setup":
        from tg_sync.sync import setup
        setup()
    
    elif args.command == "sync":
        from tg_sync.sync import sync_all, sync_channel_by_id
        if args.channel:
            sync_channel_by_id(args.channel, full=args.full or not args.recent)
        else:
            sync_all(recent=args.recent)
    
    elif args.command == "web":
        from tg_sync.web.app import app
        print("Starting web UI at http://localhost:5000")
        app.run(host="0.0.0.0", port=5000, debug=False)
    
    elif args.command == "status":
        from tg_sync.sync import get_sync_status
        from tg_sync.db import get_channels
        channels = get_channels()
        for ch in channels[:20]:
            st = get_sync_status(ch["id"])
            print(f"{ch['title'][:40]:40} | {st.get('status', 'idle'):10} | {st.get('message', '')}")


if __name__ == "__main__":
    main()