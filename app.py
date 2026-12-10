#!/usr/bin/env python3
"""
Local Mic - hear your microphone through your speakers or headphones with
minimal latency. Lives in the macOS menu bar / Windows system tray.
"""

import os
import sys
import tempfile

import numpy as np
import pystray
import sounddevice as sd
from PIL import Image, ImageDraw

APP_NAME = "Local Mic"
REPO_URL = "https://github.com/ArjoDas/local-mic"
SAMPLERATE = 48000
LATENCIES = [
    (32, "Ultra Low (~1.3ms)"),
    (64, "Low (~2.7ms)"),
    (128, "Normal (~5.3ms)"),
    (256, "High (~10.7ms)"),
]

IS_MAC = sys.platform == "darwin"
IS_WINDOWS = sys.platform == "win32"


# --- Platform helpers --------------------------------------------------------

def resource_path(relative):
    """Path to a bundled resource, both from source and inside a PyInstaller build."""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, relative)


def acquire_single_instance_lock():
    """Return an open, locked file handle, or None if another instance holds it.

    The OS releases the lock when the process exits, so the file is never deleted.
    """
    handle = open(os.path.join(tempfile.gettempdir(), "local-mic.lock"), "a")
    try:
        if IS_WINDOWS:
            import msvcrt
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        handle.close()
        return None
    return handle


def alert(title, message):
    """Show a blocking native message box."""
    if IS_MAC:
        import AppKit
        AppKit.NSApplication.sharedApplication().activateIgnoringOtherApps_(True)
        box = AppKit.NSAlert.alloc().init()
        box.setMessageText_(title)
        box.setInformativeText_(message)
        box.runModal()
    elif IS_WINDOWS:
        import ctypes
        MB_ICONINFORMATION, MB_TOPMOST = 0x40, 0x40000
        ctypes.windll.user32.MessageBoxW(None, message, title, MB_ICONINFORMATION | MB_TOPMOST)
    else:
        print(f"{title}: {message}", file=sys.stderr)


def mic_glyph(size=88):
    """Black microphone glyph on transparent, used as a macOS template image."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    s = size / 22  # drawn on a 22pt grid
    ink = (0, 0, 0, 255)
    width = round(1.5 * s)
    draw.rounded_rectangle([8 * s, 2.5 * s, 14 * s, 13 * s], radius=3 * s, fill=ink)
    draw.arc([5 * s, 6 * s, 17 * s, 16.5 * s], start=0, end=180, fill=ink, width=width)
    draw.line([11 * s, 16.5 * s, 11 * s, 19.5 * s], fill=ink, width=width)
    draw.line([7.5 * s, 19.5 * s, 14.5 * s, 19.5 * s], fill=ink, width=width)
    return img


def tray_image():
    # macOS tints template images to match the menu bar; Windows taskbars can be
    # light or dark, so use the full-color app icon there.
    if IS_MAC:
        return mic_glyph()
    return Image.open(resource_path("assets/icon.png"))


class TrayIcon(pystray.Icon):
    if IS_MAC:
        def _assert_image(self):
            super()._assert_image()
            self._icon_image.setTemplate_(True)
            self._status_item.button().setImage_(self._icon_image)


# --- App ---------------------------------------------------------------------

class LocalMicApp:
    def __init__(self):
        self.stream = None
        self.blocksize = 64
        self.hostapi = self.pick_hostapi()

        api = sd.query_hostapis(self.hostapi)
        self.input_device = api["default_input_device"]
        self.output_device = api["default_output_device"]

        self.icon = TrayIcon(APP_NAME, tray_image(), APP_NAME, menu=self.build_menu())

    @property
    def is_running(self):
        return self.stream is not None

    # Devices

    @staticmethod
    def pick_hostapi():
        """Pick one audio host API to list devices from.

        Windows lists every device once per host API (MME, DirectSound, WASAPI, ...)
        and a stream can't mix APIs, so stick to WASAPI there for lowest latency.
        """
        if IS_WINDOWS:
            for i, api in enumerate(sd.query_hostapis()):
                if "WASAPI" in api["name"]:
                    return i
        return sd.default.hostapi

    def uses_wasapi(self):
        return "WASAPI" in sd.query_hostapis(self.hostapi)["name"]

    def list_devices(self, kind):
        channels = f"max_{kind}_channels"
        return [
            (i, dev["name"])
            for i, dev in enumerate(sd.query_devices())
            if dev["hostapi"] == self.hostapi and dev[channels] > 0
        ]

    # Menu

    def build_menu(self):
        return pystray.Menu(
            pystray.MenuItem(
                lambda _: "Stop Monitoring" if self.is_running else "Start Monitoring",
                self.toggle_monitoring,
                default=IS_WINDOWS,  # left-click on the tray icon toggles
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Input Device", pystray.Menu(lambda: self.device_items("input"))),
            pystray.MenuItem("Output Device", pystray.Menu(lambda: self.device_items("output"))),
            pystray.MenuItem("Latency", pystray.Menu(lambda: self.latency_items())),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(f"About {APP_NAME}", self.show_about),
            pystray.MenuItem("Quit", self.quit_app),
        )

    def choice_item(self, label, attr, value):
        """A radio-style menu item that sets self.<attr> = value."""
        def checked(_):
            return getattr(self, attr) == value

        def select():
            self.apply(attr, value)

        return pystray.MenuItem(label, select, checked=checked, radio=True)

    def device_items(self, kind):
        attr = f"{kind}_device"
        return [self.choice_item(name, attr, idx) for idx, name in self.list_devices(kind)]

    def latency_items(self):
        return [self.choice_item(label, "blocksize", size) for size, label in LATENCIES]

    # Audio

    def audio_callback(self, indata, outdata, frames, time, status):
        """Direct passthrough callback."""
        if status:
            print(status)
        outdata[:] = indata

    def start_stream(self):
        stream = None
        try:
            stream = sd.Stream(
                device=(self.input_device, self.output_device),
                samplerate=SAMPLERATE,
                blocksize=self.blocksize,
                dtype=np.float32,
                latency="low",
                channels=1,
                callback=self.audio_callback,
                extra_settings=sd.WasapiSettings(auto_convert=True) if self.uses_wasapi() else None,
            )
            stream.start()
            self.stream = stream
        except Exception as e:
            if stream is not None:
                stream.close()
            alert("Error", f"Could not start audio stream:\n{e}")

    def stop_stream(self):
        if self.stream:
            self.stream.stop()
            self.stream.close()
            self.stream = None

    # Actions

    def toggle_monitoring(self):
        if self.is_running:
            self.stop_stream()
        else:
            self.start_stream()
        self.icon.update_menu()

    def apply(self, attr, value):
        """Change a stream setting, restarting the stream if it was running."""
        was_running = self.is_running
        self.stop_stream()
        setattr(self, attr, value)
        if was_running:
            self.start_stream()
        self.icon.update_menu()

    def show_about(self):
        alert(APP_NAME, f"Hear your microphone through your speakers\nwith minimal latency.\n\n{REPO_URL}")

    def quit_app(self):
        self.stop_stream()
        self.icon.stop()

    def on_ready(self, icon):
        icon.visible = True
        if IS_WINDOWS:
            # Windows often hides new tray icons in the overflow area.
            icon.notify("Click the microphone icon to start monitoring.", f"{APP_NAME} is running")

    def run(self):
        self.icon.run(setup=self.on_ready)


def main():
    if IS_MAC:
        import AppKit
        # Menu bar only, no Dock icon (also set via LSUIElement in the built app).
        AppKit.NSApplication.sharedApplication().setActivationPolicy_(
            AppKit.NSApplicationActivationPolicyAccessory)

    lock = acquire_single_instance_lock()  # held for the life of the process
    if lock is None:
        alert(f"{APP_NAME} is already running", "Look for the microphone icon in your menu bar or system tray.")
        sys.exit(0)

    LocalMicApp().run()


if __name__ == "__main__":
    main()
