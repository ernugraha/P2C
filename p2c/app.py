"""Command line entry point: GUI by default, --cli for a headless terminal mode."""

from __future__ import annotations

import argparse
import logging
import os
import secrets
import sys
import time

from . import __version__
from .netinfo import local_ips, make_url
from .pads import PadError
from .server import ServerRunner


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="p2c", description="Phone to Controller: use your phone as a gamepad.")
    p.add_argument("--cli", action="store_true", help="run in the terminal, without the GUI")
    p.add_argument("--port", type=int, default=8080, help="port to listen on (default: 8080)")
    p.add_argument("--host", default="0.0.0.0", help="address to bind (default: all interfaces)")
    p.add_argument("--backend", choices=["auto", "windows", "linux", "dummy"], default="auto",
                   help="virtual gamepad backend (default: auto)")
    p.add_argument("--no-token", action="store_true",
                   help="do not require the secret token in the URL (anyone on your network could play)")
    p.add_argument("--max-players", type=int, default=4, help="how many phones can connect (default: 4)")
    p.add_argument("-v", "--verbose", action="store_true", help="debug logging")
    p.add_argument("--version", action="version", version=f"p2c {__version__}")
    return p


def _gui_possible() -> bool:
    if sys.platform.startswith("linux") and not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        return False
    try:
        import tkinter  # noqa: F401
    except ImportError:
        print("[p2c] tkinter is not installed, using terminal mode "
              "(Linux: sudo apt install python3-tk).", file=sys.stderr)
        return False
    return True


def run_cli(args: argparse.Namespace) -> int:
    try:
        sys.stdout.reconfigure(line_buffering=True)  # show the URL even when piped
    except (AttributeError, ValueError):
        pass
    token = None if args.no_token else secrets.token_urlsafe(6)
    try:
        runner = ServerRunner(port=args.port, host=args.host, backend=args.backend,
                              token=token, max_pads=args.max_players)
        runner.start()
    except PadError as exc:
        print(f"\nCannot create a virtual controller:\n  {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"\nCannot start the server (is port {args.port} already in use?):\n  {exc}", file=sys.stderr)
        return 1

    urls = [make_url(ip, args.port, token) for ip in local_ips()]
    print("\nP2C is running. Open this on your phone (same Wi-Fi):\n")
    for url in urls:
        print(f"    {url}")
    try:
        import qrcode

        qr = qrcode.QRCode(border=1)
        qr.add_data(urls[0])
        qr.make(fit=True)
        print()
        qr.print_ascii(invert=True)
    except Exception:
        pass
    print("\nPress Ctrl+C to stop.")

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    runner.stop()
    return 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s", datefmt="%H:%M:%S")

    if not args.cli and _gui_possible():
        try:
            from .gui import run_gui

            run_gui(args)
            return 0
        except Exception as exc:  # e.g. tkinter cannot reach a display
            print(f"[p2c] GUI failed ({exc}), using terminal mode.", file=sys.stderr)
    return run_cli(args)
