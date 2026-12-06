# P2C — Phone to Controller

Turn your phone (or tablet) into a **virtual gamepad** for your PC over Wi-Fi. It works much like [Weylus](https://github.com/H-M-H/Weylus): open the app on your PC, click **Start**, then open the address it shows in your phone's browser. Nothing to install on the phone.

```
 Phone (browser) ── WebSocket ──▶  P2C (Python)  ──▶  virtual gamepad  ──▶  game / emulator
 touch screen                      aiohttp server      Windows: ViGEmBus (Xbox 360 / XInput)
                                                       Linux:   /dev/uinput (evdev)
```

- One Python app for **Windows and Linux** (dual-boot friendly).
- Shows up as an **Xbox 360 (XInput) controller**, so it works with Dolphin, Steam and almost any PC game.
- **Up to 4 players**: every phone that connects becomes its own controller.
- Full multi-touch (sticks + buttons at the same time), 8-way D-pad, analog-style L2/R2, haptic feedback on the phone.
- A secret token in the URL/QR code keeps other people on your Wi-Fi from joining in.

## Installation

Requires Python 3.9+.

```bash
git clone https://github.com/<your-username>/P2C.git
cd P2C
pip install -e .
```

The OS-specific dependency (`vgamepad` on Windows, `evdev` on Linux) is installed automatically.

### Windows

1. Install the **ViGEmBus** driver: <https://github.com/nefarius/ViGEmBus/releases>
   (the project is no longer maintained by its author, but it still works on Windows 10/11).
2. Run `p2c`. If Windows Firewall asks, allow Python on **private networks**.

### Linux

```bash
sudo modprobe uinput
# to avoid needing sudo, give your user access to /dev/uinput:
echo 'KERNEL=="uinput", MODE="0660", GROUP="input", OPTIONS+="static_node=uinput"' | sudo tee /etc/udev/rules.d/99-p2c-uinput.rules
sudo usermod -aG input $USER
sudo udevadm control --reload-rules && sudo udevadm trigger
# then log out and back in (or reboot). To load the module on every boot:
echo uinput | sudo tee /etc/modules-load.d/uinput.conf
```

The GUI window needs Tk: `sudo apt install python3-tk` (Debian/Ubuntu) or `sudo pacman -S tk` (Arch).
If `pip install evdev` fails to build, install `python3-dev` and a compiler (`build-essential`) first.
Without Tk, P2C automatically falls back to terminal mode.

## Usage

```bash
p2c              # GUI window
p2c --cli        # terminal mode (prints the URL + a QR code)
python -m p2c    # same thing, no `pip install` needed
```

1. Click **Start**. A URL like `http://192.168.1.5:8080/?token=aB3dE9xQ` and a QR code appear.
2. On your phone (same Wi-Fi as the PC), scan the QR code or type the URL into the browser.
3. Rotate the phone to **landscape** and tap ⛶ for fullscreen. That's it, the controller is live.

**Tips**
- **Stick click (L3/R3)**: tap a stick once, then touch and hold it again (double-tap + hold).
- **⚙ Settings**: turn vibration off, switch button labels between PlayStation and Xbox. The layout is the same: ✕ = A, ○ = B, □ = X, △ = Y.
- The `P1 · 8 ms` badge at the top is your player number and the ping to the PC.
- Lowest latency: 5 GHz Wi-Fi, or turn on your phone's hotspot and connect the PC to it (USB tethering works too).
- The phone screen may turn off if you don't touch it for a while; raise the screen timeout in your phone's settings.
- iPhone: Safari doesn't support vibration or fullscreen. Use *Add to Home Screen* to get rid of the browser bars.

### Command line options

| Option | What it does |
| --- | --- |
| `--port 8080` | Server port |
| `--host 0.0.0.0` | Address to bind (default: all interfaces) |
| `--no-token` | Disable the token (anyone on the network can play; not recommended) |
| `--max-players 4` | How many phones may connect |
| `--backend auto\|windows\|linux\|dummy` | Choose the gamepad backend |
| `-v` | Debug logging |

## Dolphin setup

- **Windows**: Controllers → GameCube Controller Port 1 → *Standard Controller* → Configure. Pick the device `XInput/0/Gamepad`, then press **Default** or map the buttons manually.
- **Linux**: the device is named `evdev/0/P2C Virtual Gamepad 1`.

Quick way to check that the virtual controller is alive: on Windows open `joy.cpl` (*Set up USB game controllers*); on Linux use `evtest` or `jstest-gtk`.

## Troubleshooting

| Problem | Fix |
| --- | --- |
| The phone can't open the URL | Make sure both are on the same network; allow Python through the firewall; check whether the Wi-Fi has *AP/client isolation* enabled (common on public/campus Wi-Fi); try another IP in the *Network address* dropdown. |
| "Wrong or missing token" | Scan the QR code again. A new token is generated every time you press Start. |
| "Could not create a virtual Xbox 360 controller" | ViGEmBus isn't installed (see the Windows section). |
| "Cannot open /dev/uinput" | See the *Linux* section; for a quick test, run with `sudo`. |
| Buttons feel laggy | Use 5 GHz or your phone's hotspot; check the ms value at the top of the screen. |

## Security

P2C is meant for local networks only. Traffic is not encrypted (plain HTTP/WS) and the token only keeps casual users on the same network out. Do not expose this port to the internet.

## Status & roadmap

Version 0.1. Automatically tested so far: the server, the protocol, and the controller page (multi-touch in Chrome against a test backend). The Windows (vgamepad) and Linux (uinput) backends were written against each library's documentation but still need testing on real machines; please open an issue if something is off.

Ideas for later: rumble on Linux, DualShock 4 emulation on Windows (vgamepad supports it), gyro, optional HTTPS, a layout editor, and a `.exe` build via PyInstaller.

## Development

```bash
python -m unittest -v     # server & protocol tests (use the dummy backend)
```

Layout:

```
p2c/
  app.py          # CLI and GUI/terminal selection
  gui.py          # Tk window: Start/Stop, URL, QR code
  server.py       # aiohttp: page + WebSocket, one pad per phone
  protocol.py     # message format and button bitmask
  netinfo.py      # find the LAN IP
  pads/           # backends: windows.py (ViGEm), linux.py (uinput), dummy.py
  web/index.html  # the whole controller UI (HTML/CSS/JS, no dependencies)
```
