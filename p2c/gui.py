"""Tiny Tk window: Start/Stop, the URL for the phone, and a QR code."""

from __future__ import annotations

import secrets
import tkinter as tk
from tkinter import messagebox, ttk

from .netinfo import local_ips, make_url
from .pads import PadError
from .server import ServerRunner

try:
    import qrcode
except ImportError:  # the QR code is a nice-to-have
    qrcode = None

QR_PX = 220


class App(tk.Tk):
    def __init__(self, args):
        super().__init__()
        self.args = args
        self.runner: ServerRunner | None = None
        self.token: str | None = None

        self.title("P2C - Phone to Controller")
        self.resizable(False, False)
        self.protocol("WM_DELETE_WINDOW", self.on_close)

        self.port_var = tk.StringVar(value=str(args.port))
        self.token_var = tk.BooleanVar(value=not args.no_token)
        self.ip_var = tk.StringVar()
        self.url_var = tk.StringVar()
        self.status_var = tk.StringVar(value="Stopped")

        body = ttk.Frame(self, padding=14)
        body.grid()

        top = ttk.Frame(body)
        top.grid(row=0, column=0, sticky="we")
        ttk.Label(top, text="Port:").pack(side="left")
        self.port_entry = ttk.Entry(top, textvariable=self.port_var, width=7)
        self.port_entry.pack(side="left", padx=(4, 12))
        self.token_check = ttk.Checkbutton(top, text="Require token", variable=self.token_var)
        self.token_check.pack(side="left")
        self.start_btn = ttk.Button(top, text="Start", command=self.toggle, width=10)
        self.start_btn.pack(side="right")

        ttk.Label(body, text="Network address:").grid(row=1, column=0, sticky="w", pady=(12, 0))
        self.ip_box = ttk.Combobox(body, textvariable=self.ip_var, state="readonly", width=30)
        self.ip_box.grid(row=2, column=0, sticky="we")
        self.ip_box.bind("<<ComboboxSelected>>", lambda _e: self.refresh_url())
        self._load_ips()

        ttk.Label(body, text="Open this on your phone (same Wi-Fi):").grid(row=3, column=0, sticky="w", pady=(12, 0))
        url_row = ttk.Frame(body)
        url_row.grid(row=4, column=0, sticky="we")
        ttk.Entry(url_row, textvariable=self.url_var, state="readonly", width=40).pack(side="left", fill="x", expand=True)
        ttk.Button(url_row, text="Copy", width=6, command=self.copy_url).pack(side="left", padx=(6, 0))

        self.qr = tk.Canvas(body, width=QR_PX, height=QR_PX, bg="white", highlightthickness=1,
                            highlightbackground="#bbbbbb")
        self.qr.grid(row=5, column=0, pady=12)
        self._qr_placeholder("Press Start")

        ttk.Label(body, textvariable=self.status_var).grid(row=6, column=0, sticky="w")

    # -- helpers ------------------------------------------------------------------

    def _load_ips(self) -> None:
        ips = local_ips()
        self.ip_box["values"] = ips
        if self.ip_var.get() not in ips:
            self.ip_var.set(ips[0])

    def _qr_placeholder(self, text: str) -> None:
        self.qr.delete("all")
        self.qr.create_text(QR_PX // 2, QR_PX // 2, text=text, fill="#888888")

    def _draw_qr(self, url: str) -> None:
        if qrcode is None:
            self._qr_placeholder("pip install qrcode\nfor a QR code")
            return
        qr = qrcode.QRCode(border=2, error_correction=qrcode.constants.ERROR_CORRECT_M)
        qr.add_data(url)
        qr.make(fit=True)
        matrix = qr.get_matrix()
        cell = QR_PX // len(matrix)
        offset = (QR_PX - cell * len(matrix)) // 2
        self.qr.delete("all")
        for y, row in enumerate(matrix):
            for x, dark in enumerate(row):
                if dark:
                    x0, y0 = offset + x * cell, offset + y * cell
                    self.qr.create_rectangle(x0, y0, x0 + cell, y0 + cell, fill="black", outline="")

    def refresh_url(self) -> None:
        if self.runner is None:
            return
        url = make_url(self.ip_var.get(), self.runner.server.port, self.token)
        self.url_var.set(url)
        self._draw_qr(url)

    def copy_url(self) -> None:
        if self.url_var.get():
            self.clipboard_clear()
            self.clipboard_append(self.url_var.get())

    # -- actions ------------------------------------------------------------------

    def toggle(self) -> None:
        self.stop() if self.runner else self.start()

    def start(self) -> None:
        try:
            port = int(self.port_var.get())
            if not 1 <= port <= 65535:
                raise ValueError
        except ValueError:
            messagebox.showerror("Invalid port", "Port must be a number between 1 and 65535.")
            return

        self.token = secrets.token_urlsafe(6) if self.token_var.get() else None
        try:
            runner = ServerRunner(port=port, host=self.args.host, backend=self.args.backend,
                                  token=self.token, max_pads=self.args.max_players)
            runner.start()
        except PadError as exc:
            messagebox.showerror("Cannot create a virtual controller", str(exc))
            return
        except OSError as exc:
            messagebox.showerror("Cannot start the server", f"Port {port} may already be in use.\n\n{exc}")
            return
        except Exception as exc:
            messagebox.showerror("Error", repr(exc))
            return

        self.runner = runner
        self._load_ips()
        self.refresh_url()
        self.start_btn.configure(text="Stop")
        for w in (self.port_entry, self.token_check):
            w.state(["disabled"])
        self.poll()

    def stop(self) -> None:
        if self.runner:
            self.runner.stop()
            self.runner = None
        self.start_btn.configure(text="Start")
        for w in (self.port_entry, self.token_check):
            w.state(["!disabled"])
        self.url_var.set("")
        self._qr_placeholder("Press Start")
        self.status_var.set("Stopped")

    def poll(self) -> None:
        if self.runner is None:
            return
        n = self.runner.server.player_count
        self.status_var.set(f"Running - {n} player{'s' if n != 1 else ''} connected")
        self.after(500, self.poll)

    def on_close(self) -> None:
        self.stop()
        self.destroy()


def run_gui(args) -> None:
    App(args).mainloop()
