# PyInstaller build spec. Build on the OS you're targeting:
#   pyinstaller local-mic.spec
# macOS -> dist/Local Mic.app   Windows -> dist/Local Mic/Local Mic.exe
import sys

APP_NAME = "Local Mic"
VERSION = "1.0.0"

a = Analysis(
    ["app.py"],
    datas=[("assets/icon.png", "assets")],
    excludes=["tkinter"],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name=APP_NAME,
    console=False,
    icon="assets/icon.png",  # converted to .icns/.ico by Pillow
)
coll = COLLECT(exe, a.binaries, a.datas, name=APP_NAME)

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name=f"{APP_NAME}.app",
        icon="assets/icon.png",
        bundle_identifier="com.arjodas.localmic",
        version=VERSION,
        info_plist={
            "CFBundleDisplayName": APP_NAME,
            "LSUIElement": True,  # menu bar only, no Dock icon
            "NSHighResolutionCapable": True,
            "NSMicrophoneUsageDescription": f"{APP_NAME} needs microphone access to play your mic through your speakers.",
        },
    )
