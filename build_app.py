#!/usr/bin/env python3
"""
build_app.py
Automated PyInstaller packaging script for School_Maintenance_App.py

Usage:
    1. Place this file in the same folder as School_Maintenance_App.py
    2. Place logo.icns (macOS) and/or logo.ico (Windows) in that same folder
    3. Run:  python3 build_app.py
    4. Grab your standalone executable from the 'dist/' folder
"""

import os
import sys
import subprocess
import platform

APP_NAME    = "SchoolMaintenance"
SCRIPT_NAME = "School_Maintenance_App.py"


def build():
    # Ensure PyInstaller and all app dependencies are installed
    subprocess.check_call([sys.executable, "-m", "pip", "install", "pyinstaller"])
    req_file = next(
        (p for p in ("requirements.txt", "Requirements.txt") if os.path.exists(p)),
        None,
    )
    if req_file:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", req_file])

    os_type = platform.system()

    cmd = [
        "pyinstaller",
        "--noconfirm",
        "--windowed",      # suppress terminal window on launch
        "--clean",
        f"--name={APP_NAME}",
    ]

    # Bundle the splash screen image if present, using the OS-correct
    # --add-data separator (":" on macOS/Linux, ";" on Windows).
    if os.path.exists("splash.png"):
        sep = ";" if platform.system() == "Windows" else ":"
        cmd.append(f"--add-data=splash.png{sep}.")
    else:
        print("⚠️  splash.png not found — app will launch without a loading screen.")

    if os_type == "Darwin":
        print("🍏 Building for macOS...")
        # NOTE: --onefile is deliberately NOT used on macOS.
        # --windowed alone already produces a single, clean, double-clickable
        # SchoolMaintenance.app bundle. Adding --onefile makes PyInstaller
        # ALSO emit a second, separate raw Unix binary next to it (the
        # generic black "exec" icon you may have seen) and makes every
        # launch slower because a onefile app has to silently re-extract
        # itself into a temp folder each time it starts.
        if os.path.exists("logo.icns"):
            cmd.append("--icon=logo.icns")
        else:
            print("⚠️  logo.icns not found — building without a custom icon.")
        if os.path.exists("entitlements.plist"):
            cmd.append("--osx-entitlements-file=entitlements.plist")
        else:
            print("⚠️  entitlements.plist not found — app may crash silently "
                  "on launch (macOS hardened runtime blocks Python's dynamic "
                  "memory use without this).")
        # Note: universal2 (Intel + Apple Silicon in one binary) requires a
        # universal2 Python interpreter (e.g. from python.org), which Homebrew
        # does not provide. Building natively for the machine's own
        # architecture (arm64 on M-series Macs) avoids "not a fat binary"
        # errors. Uncomment the line below only if you installed Python via
        # the official python.org universal2 installer.
        # cmd.append("--target-architecture=universal2")

    elif os_type == "Windows":
        print("🪟 Building for Windows...")
        cmd.append("--onefile")   # single .exe is the right call on Windows
        if os.path.exists("logo.ico"):
            cmd.append("--icon=logo.ico")
        else:
            print("⚠️  logo.ico not found — building without a custom icon.")

    else:
        print("🐧 Building for Linux...")
        cmd.append("--onefile")

    if not os.path.exists(SCRIPT_NAME):
        print(f"❌ {SCRIPT_NAME} not found in this folder. Aborting.")
        sys.exit(1)

    cmd.append(SCRIPT_NAME)

    print(f"Executing: {' '.join(cmd)}")
    subprocess.run(cmd, check=True)

    if os_type == "Darwin":
        app_path = os.path.join("dist", f"{APP_NAME}.app")
        if os.path.exists(app_path):
            # Re-sign with entitlements explicitly. PyInstaller signs the
            # bundle automatically during build, but that automatic pass
            # doesn't reliably apply --osx-entitlements-file to every nested
            # binary, which is a common cause of "icon bounces once in the
            # dock then disappears, no error" launch failures.
            if os.path.exists("entitlements.plist"):
                subprocess.run(
                    ["codesign", "--force", "--deep", "--sign", "-",
                     "--entitlements", "entitlements.plist", app_path],
                    check=False,
                )
                print(f"🔏 Re-signed {app_path} with entitlements.")
            # Unsigned apps get a "quarantine" flag from Gatekeeper that
            # blocks double-click launch with no clear error, and triggers a
            # slow (10-30+ second) malware scan on first launch. Stripping
            # the flag here means this LOCAL build launches immediately.
            # (This only helps on this machine. Anyone you send the .app to
            # will have it re-quarantined by macOS on download/AirDrop, and
            # will hit the same scan + a "not verified" warning once. That's
            # only fully avoidable with a paid Apple Developer ID + notarization.)
            subprocess.run(["xattr", "-cr", app_path], check=False)
            print(f"🔓 Removed quarantine flag from {app_path}")
            print(f"👉 Your app is ready: {app_path} — just double-click it.")

    print(f"\n✅ Build complete! Check the 'dist' folder for your executable.")


if __name__ == "__main__":
    build()