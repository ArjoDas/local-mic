# Local Mic 🎙

A lightweight, low-latency audio monitor for macOS and Windows. Hear your microphone through your speakers or headphones in real time, from the menu bar or system tray.

## Features

- **Low latency** - small audio buffers, with the real latency shown in the menu
- **Menu bar / tray app** - stays out of the way
- **Device switching** - change input/output or latency while monitoring; newly connected devices appear when you start monitoring or click **Refresh Devices**
- **No accounts, no tracking**

## Use cases

- Test your microphone setup
- Monitor yourself while recording podcasts or streaming
- Practice singing or speaking

## Build the app

There are no releases. Build it on the OS you want to run it on (Python 3.9+), or download the zip for your OS from the latest successful [build workflow run](https://github.com/ArjoDas/local-mic/actions/workflows/build.yml) (GitHub sign-in required).

CI builds are unsigned: on macOS, right-click the app → **Open** the first time; on Windows, choose **More info → Run anyway** if SmartScreen warns.

### macOS

```bash
git clone https://github.com/ArjoDas/local-mic.git
cd local-mic
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-build.txt
pyinstaller local-mic.spec
```

The app is at `dist/Local Mic.app`. Drag it to Applications and open it; macOS asks for microphone access on first start.

### Windows

```powershell
git clone https://github.com/ArjoDas/local-mic.git
cd local-mic
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements-build.txt
pyinstaller local-mic.spec
```

Run `dist\Local Mic\Local Mic.exe`. Keep the whole `dist\Local Mic` folder together; it contains the app's libraries. If microphone access is blocked, enable it under **Settings → Privacy & security → Microphone → Let desktop apps access your microphone**.

## Run from source

```bash
pip install -r requirements.txt
python app.py
```

`monitor.py` is a terminal-only version with no tray icon (`python monitor.py --help`).

## Usage

1. Click the microphone icon in the menu bar (macOS) or system tray (Windows)
2. Pick your **Input Device** and **Output Device**
3. Click **Start Monitoring** (on Windows, left-clicking the icon also toggles it)
4. Lower the **Latency** for less delay, or raise it if you hear crackling. The current delay is shown under **Stop Monitoring**

Use headphones to avoid feedback.

## Tech

- [sounddevice](https://python-sounddevice.readthedocs.io/) (PortAudio bindings)
- [pystray](https://github.com/moses-palmer/pystray) (menu bar / tray icon)
- [PyInstaller](https://pyinstaller.org/) (app builds)

---

Forked from [hear-yourself](https://github.com/gabrycina/hear-yourself) by gabrycina.
