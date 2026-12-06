# P2C — Phone to Controller

Ubah HP (atau tablet) jadi **gamepad virtual** untuk PC lewat Wi-Fi. Cara kerjanya mirip [Weylus](https://github.com/H-M-H/Weylus): buka app di PC, klik **Start**, lalu buka alamat yang muncul di browser HP. Tidak perlu install apa-apa di HP.

```
 HP (browser)  ── WebSocket ──▶  P2C (Python)  ──▶  gamepad virtual  ──▶  game / emulator
 layar sentuh                     server aiohttp      Windows: ViGEmBus (Xbox 360 / XInput)
                                                      Linux:   /dev/uinput (evdev)
```

- Satu aplikasi Python untuk **Windows & Linux** (dual boot friendly).
- Terdeteksi sebagai **controller Xbox 360 (XInput)**, jadi jalan di Dolphin, Steam, dan hampir semua game PC.
- **Sampai 4 pemain**: setiap HP yang tersambung jadi controller sendiri.
- Multi-touch penuh (stick + tombol sekaligus), D-pad 8 arah, L2/R2, getar (haptic) di HP.
- Ada token rahasia di URL/QR supaya orang lain di Wi-Fi yang sama tidak bisa ikut main.

## Instalasi

Butuh Python 3.9+.

```bash
git clone https://github.com/<username-kamu>/P2C.git
cd P2C
pip install -e .
```

Dependensi yang sesuai OS (`vgamepad` di Windows, `evdev` di Linux) ikut terpasang otomatis.

### Windows

1. Install driver **ViGEmBus**: <https://github.com/nefarius/ViGEmBus/releases>
   (proyeknya sudah dihentikan pengembangnya, tapi masih berfungsi di Windows 10/11).
2. Jalankan `p2c`. Kalau muncul peringatan Windows Firewall, izinkan untuk **jaringan privat**.

### Linux

```bash
sudo modprobe uinput
# supaya tidak perlu sudo, beri akses ke /dev/uinput:
echo 'KERNEL=="uinput", MODE="0660", GROUP="input", OPTIONS+="static_node=uinput"' | sudo tee /etc/udev/rules.d/99-p2c-uinput.rules
sudo usermod -aG input $USER
sudo udevadm control --reload-rules && sudo udevadm trigger
# lalu logout/login (atau reboot). Untuk autoload saat boot:
echo uinput | sudo tee /etc/modules-load.d/uinput.conf
```

Untuk jendela GUI butuh Tk: `sudo apt install python3-tk` (Debian/Ubuntu) atau `sudo pacman -S tk` (Arch).
Kalau `pip install evdev` gagal build, install dulu `python3-dev` dan compiler (`build-essential`).
Tanpa Tk, P2C otomatis jalan di mode terminal.

## Cara pakai

```bash
p2c              # jendela GUI
p2c --cli        # mode terminal (menampilkan URL + QR di terminal)
python -m p2c    # sama saja, tanpa perlu `pip install`
```

1. Klik **Start**. Muncul URL seperti `http://192.168.1.5:8080/?token=aB3dE9xQ` dan QR code.
2. Di HP (harus satu Wi-Fi dengan PC): scan QR atau ketik URL-nya di browser.
3. Putar HP ke **landscape**, tekan ⛶ untuk fullscreen. Selesai, controller sudah aktif.

**Tips**
- **Stick click (L3/R3)**: tap stick sekali, lalu sentuh dan tahan lagi (double-tap + hold).
- **⚙ Settings**: matikan getar, ganti label tombol PlayStation ↔ Xbox. Tata letak sama; ✕ = A, ○ = B, □ = X, △ = Y.
- Indikator `P1 · 8 ms` di atas = nomor pemain dan latensi ping ke PC.
- Latensi paling rendah: Wi-Fi 5 GHz, atau nyalakan hotspot HP lalu sambungkan PC ke sana (USB tethering juga bisa).
- Layar HP bisa mati sendiri kalau lama tidak disentuh; naikkan *screen timeout* di pengaturan HP.
- iPhone: getar dan fullscreen tidak didukung Safari. Pakai *Add to Home Screen* supaya tampil tanpa bar browser.

### Opsi command line

| Opsi | Fungsi |
| --- | --- |
| `--port 8080` | Port server |
| `--host 0.0.0.0` | Alamat bind (default: semua interface) |
| `--no-token` | Matikan token (siapa pun di jaringan bisa main — tidak disarankan) |
| `--max-players 4` | Jumlah HP yang boleh tersambung |
| `--backend auto\|windows\|linux\|dummy` | Pilih backend gamepad |
| `-v` | Log debug |

## Setting di Dolphin

- **Windows**: Controllers → GameCube Controller Port 1 → *Standard Controller* → Configure. Pilih device `XInput/0/Gamepad`, lalu tekan **Default** atau petakan manual.
- **Linux**: device-nya bernama `evdev/0/P2C Virtual Gamepad 1`.

Cara cepat mengecek controller virtualnya hidup: di Windows buka `joy.cpl` (*Set up USB game controllers*); di Linux pakai `evtest` atau `jstest-gtk`.

## Troubleshooting

| Masalah | Solusi |
| --- | --- |
| HP tidak bisa membuka URL | Pastikan satu jaringan; izinkan Python di firewall; cek apakah Wi-Fi mengaktifkan *AP/client isolation* (umum di Wi-Fi publik/kampus); coba IP lain di dropdown *Network address*. |
| "Wrong or missing token" | Scan ulang QR. Token baru dibuat setiap kali Start ditekan. |
| "Could not create a virtual Xbox 360 controller" | ViGEmBus belum terpasang (lihat bagian Windows). |
| "Cannot open /dev/uinput" | Lihat bagian *Linux*; untuk tes cepat jalankan dengan `sudo`. |
| Tombol terasa telat | Pakai 5 GHz / hotspot HP; lihat angka ms di atas layar. |

## Keamanan

P2C hanya untuk jaringan lokal. Lalu lintasnya tidak dienkripsi (HTTP/WS biasa) dan token hanya mencegah orang iseng di jaringan yang sama. Jangan buka port ini ke internet.

## Status & rencana

Versi 0.1. Yang sudah teruji otomatis: server, protokol, dan halaman controller (multi-touch di Chrome terhadap backend uji). Backend Windows (vgamepad) dan Linux (uinput) ditulis sesuai dokumentasi masing-masing library, tapi perlu dicoba langsung di mesin nyata — laporkan lewat Issues kalau ada yang salah.

Ide berikutnya: getar balik (rumble) di Linux, emulasi DualShock 4 di Windows (vgamepad mendukungnya), gyro, HTTPS opsional, editor tata letak, dan paket `.exe` lewat PyInstaller.

## Pengembangan

```bash
python -m unittest -v     # tes server & protokol (pakai backend dummy)
```

Struktur:

```
p2c/
  app.py        # CLI & pemilihan GUI/terminal
  gui.py        # jendela Tk: Start/Stop, URL, QR
  server.py     # aiohttp: halaman + WebSocket, satu pad per HP
  protocol.py   # format pesan & bitmask tombol
  netinfo.py    # cari IP LAN
  pads/         # backend: windows.py (ViGEm), linux.py (uinput), dummy.py
  web/index.html  # seluruh UI controller (HTML/CSS/JS, tanpa dependensi)
```
