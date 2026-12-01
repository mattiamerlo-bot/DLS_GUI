"""Automatic update of DLS GUI from the GitHub releases.

At start-up the GUI checks (in a background thread) the latest release of the GitHub repository
in version.GITHUB_REPO. If it is newer than version.__version__ a dialog offers to:
  - Windows: download the installer and run it (the GUI is closed and reopened after the update)
  - Linux (.deb): download the package and install it with the system authentication dialog (pkexec)
  - macOS: download the .dmg and open it (drag DLS GUI into Applications)
When the GUI is run from the Python sources, or no installer exists for the platform,
the release page is opened in the browser instead.

The installer names are fixed (no version number), so that the links
https://github.com/<repo>/releases/latest/download/<name> always point to the latest version.
"""
import json
import os
import platform
import re
import subprocess
import sys
import tempfile
import threading
import urllib.request
import webbrowser
from tkinter import BooleanVar, Checkbutton, Frame, Label, Text, Toplevel, messagebox, ttk

from version import __version__, GITHUB_REPO

API_LATEST = "https://api.github.com/repos/" + GITHUB_REPO + "/releases/latest"
RELEASES_PAGE = "https://github.com/" + GITHUB_REPO + "/releases"
USER_AGENT = "DLS_GUI-updater/" + __version__

ASSET_WINDOWS = "DLS_GUI-windows-x64-setup.exe"
ASSET_LINUX = "DLS_GUI-linux-amd64.deb"
ASSET_MAC_ARM = "DLS_GUI-macos-arm64.dmg"
ASSET_MAC_INTEL = "DLS_GUI-macos-x86_64.dmg"

# Name of the mutex held by the GUI on Windows: the installer waits for the GUI to close
WINDOWS_MUTEX = "DLS_GUI_Running_Mutex"


# ----------------------------------------------------------------------------------------------
# Version and platform
# ----------------------------------------------------------------------------------------------
def Parse_Version(text):
    """'v1.2.3' -> (1, 2, 3). Missing parts are 0, anything after the numbers is ignored."""
    match = re.match(r"\s*v?(\d+)(?:\.(\d+))?(?:\.(\d+))?", str(text))
    if not match:
        return (0, 0, 0)
    return tuple(int(part) if part else 0 for part in match.groups())


def Is_Newer(remote, local=__version__):
    return Parse_Version(remote) > Parse_Version(local)


def Is_Frozen():
    """True for the compiled program (installer / zip), False when run with python DLS_GUI.py"""
    return bool(getattr(sys, "frozen", False))


def Asset_Name():
    """Name of the installer for this computer (None if there is none)"""
    if sys.platform == "win32":
        return ASSET_WINDOWS
    if sys.platform == "darwin":
        return ASSET_MAC_ARM if platform.machine().lower() in ("arm64", "aarch64") else ASSET_MAC_INTEL
    if sys.platform.startswith("linux") and platform.machine().lower() in ("x86_64", "amd64"):
        return ASSET_LINUX
    return None


def Hold_Running_Mutex():
    """Windows: create a named mutex that exists while the GUI runs. The installer waits for it to
    disappear before replacing the files (they are locked while the program runs)."""
    if sys.platform != "win32":
        return None
    try:
        import ctypes
        return ctypes.windll.kernel32.CreateMutexW(None, False, WINDOWS_MUTEX)
    except Exception:
        return None


# ----------------------------------------------------------------------------------------------
# Settings (automatic check on/off, skipped version)
# ----------------------------------------------------------------------------------------------
def Settings_Path():
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
    elif sys.platform == "darwin":
        base = os.path.expanduser("~/Library/Application Support")
    else:
        base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return os.path.join(base, "DLS_GUI", "settings.json")


def Load_Settings():
    try:
        with open(Settings_Path(), "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def Save_Settings(settings):
    try:
        path = Settings_Path()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(settings, f, indent=2)
    except Exception:
        pass


# ----------------------------------------------------------------------------------------------
# GitHub
# ----------------------------------------------------------------------------------------------
def _Ssl_Context():
    import ssl
    try:
        import certifi  # bundled in the compiled program: the system certificates may be missing (macOS)
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return ssl.create_default_context()


def _Open(url, timeout):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT,
                                                   "Accept": "application/vnd.github+json"})
    return urllib.request.urlopen(request, timeout=timeout, context=_Ssl_Context())


def Latest_Release(timeout=10):
    """Information on the latest GitHub release: dict(version, tag, notes, page, asset_url, asset_name, asset_size)"""
    with _Open(API_LATEST, timeout) as response:
        data = json.loads(response.read().decode("utf-8"))
    tag = data.get("tag_name", "")
    info = {"version": ".".join(str(n) for n in Parse_Version(tag)), "tag": tag,
            # Only the changelog part of the release notes (the download table follows it)
            "notes": (data.get("body") or "").split("### Download")[0].strip(), "page": data.get("html_url") or RELEASES_PAGE,
            "asset_url": None, "asset_name": None, "asset_size": 0}
    wanted = Asset_Name()
    for asset in data.get("assets", []):
        if asset.get("name") == wanted:
            info["asset_url"] = asset.get("browser_download_url")
            info["asset_name"] = wanted
            info["asset_size"] = asset.get("size") or 0
    return info


def Download(url, destination, progress=None, cancelled=None, timeout=30):
    """Download url into destination. progress(done_bytes, total_bytes) is called during the download"""
    with _Open(url, timeout) as response:
        total = int(response.headers.get("Content-Length") or 0)
        done = 0
        with open(destination + ".part", "wb") as out:
            while True:
                if cancelled is not None and cancelled():
                    raise InterruptedError("Download cancelled")
                chunk = response.read(256 * 1024)
                if not chunk:
                    break
                out.write(chunk)
                done += len(chunk)
                if progress is not None:
                    progress(done, total)
    if total and done != total:
        raise IOError("Incomplete download (%d of %d bytes)" % (done, total))
    if os.path.exists(destination):
        os.remove(destination)
    os.replace(destination + ".part", destination)
    return destination


# ----------------------------------------------------------------------------------------------
# Running a function in a thread without touching tkinter outside the main thread
# ----------------------------------------------------------------------------------------------
def _Run_In_Thread(root, work, done, poll_ms=200):
    """Run work() in a thread, then call done(result, error) in the tkinter thread"""
    state = {}

    def target():
        try:
            state["result"] = work()
        except Exception as error:  # reported to done()
            state["error"] = error
        state["finished"] = True

    threading.Thread(target=target, daemon=True).start()

    def poll():
        if state.get("finished"):
            done(state.get("result"), state.get("error"))
        else:
            root.after(poll_ms, poll)

    root.after(poll_ms, poll)


# ----------------------------------------------------------------------------------------------
# GUI
# ----------------------------------------------------------------------------------------------
def Start_Automatic_Check(root, delay_ms=2500):
    """Called at start-up: silent check (no message when there is no update or no internet)"""
    if not Load_Settings().get("auto_check", True):
        return

    def done(info, error):
        if error is not None or info is None or not Is_Newer(info["version"]):
            return
        if Load_Settings().get("skipped_version") == info["version"]:
            return
        Show_Update_Dialog(root, info, automatic=True)

    root.after(delay_ms, lambda: _Run_In_Thread(root, Latest_Release, done))


def Check_Now(root):
    """Menu Help -> Check for Updates"""
    def done(info, error):
        if error is not None:
            messagebox.showerror("Check for Updates",
                                 "Could not contact GitHub:\n" + str(error) +
                                 "\n\nCheck the internet connection or visit\n" + RELEASES_PAGE, parent=root)
        elif not Is_Newer(info["version"]):
            messagebox.showinfo("Check for Updates",
                                "DLS GUI is up to date (version " + __version__ + ").", parent=root)
        else:
            Show_Update_Dialog(root, info, automatic=False)

    _Run_In_Thread(root, Latest_Release, done)


def Show_Update_Dialog(root, info, automatic):
    top = Toplevel(root)
    top.title("DLS GUI - Update available")
    top.transient(root)
    top.resizable(False, False)

    Label(top, text="A new version of DLS GUI is available: " + info["version"],
          font=("TkDefaultFont", 11, "bold")).pack(padx=15, pady=(15, 2), anchor="w")
    Label(top, text="Installed version: " + __version__).pack(padx=15, anchor="w")

    if info["notes"].strip():
        Label(top, text="What's new:").pack(padx=15, pady=(10, 0), anchor="w")
        notes = Text(top, width=70, height=12, wrap="word", font="TkDefaultFont")
        # Markdown of the release notes shown as plain text
        text = re.sub(r"^#+\s*", "", info["notes"].replace("\r", ""), flags=re.M)
        text = re.sub(r"^\s*[-*] ", "  \u2022 ", text, flags=re.M).replace("**", "")
        notes.insert("1.0", text.strip())
        notes.configure(state="disabled")
        notes.pack(padx=15, pady=2)

    auto_var = BooleanVar(value=Load_Settings().get("auto_check", True))

    def save_auto():
        settings = Load_Settings()
        settings["auto_check"] = bool(auto_var.get())
        Save_Settings(settings)

    Checkbutton(top, text="Check for updates when DLS GUI starts", variable=auto_var,
                command=save_auto).pack(padx=15, pady=(8, 0), anchor="w")

    can_install = Is_Frozen() and info["asset_url"] is not None
    if not can_install:
        reason = ("You are running DLS GUI from the Python sources: update them with git pull."
                  if not Is_Frozen() else "There is no installer for this system in the release.")
        Label(top, text=reason, fg="gray30").pack(padx=15, pady=(8, 0), anchor="w")

    buttons = Frame(top)
    buttons.pack(padx=15, pady=15, fill="x")

    def update_now():
        top.destroy()
        Download_And_Install(root, info)

    def open_page():
        webbrowser.open(info["page"])
        top.destroy()

    def skip():
        settings = Load_Settings()
        settings["skipped_version"] = info["version"]
        Save_Settings(settings)
        top.destroy()

    if can_install:
        ttk.Button(buttons, text="Update now", command=update_now).pack(side="left")
    ttk.Button(buttons, text="Open release page", command=open_page).pack(side="left", padx=5)
    ttk.Button(buttons, text="Later", command=top.destroy).pack(side="right")
    if automatic:
        ttk.Button(buttons, text="Skip this version", command=skip).pack(side="right", padx=5)
    top.grab_set()


def Download_And_Install(root, info):
    top = Toplevel(root)
    top.title("DLS GUI - Downloading update")
    top.transient(root)
    top.resizable(False, False)
    label = Label(top, text="Downloading " + info["asset_name"] + " ...")
    label.pack(padx=15, pady=(15, 5), anchor="w")
    bar = ttk.Progressbar(top, length=380, mode="determinate", maximum=100)
    bar.pack(padx=15, pady=5)
    state = {"done": 0, "total": info["asset_size"], "cancel": False}

    def cancel():
        state["cancel"] = True

    ttk.Button(top, text="Cancel", command=cancel).pack(pady=(5, 15))
    top.protocol("WM_DELETE_WINDOW", cancel)
    top.grab_set()

    folder = tempfile.mkdtemp(prefix="DLS_GUI_update_")
    destination = os.path.join(folder, info["asset_name"])

    def progress(done, total):
        state["done"], state["total"] = done, total or state["total"]

    def refresh():
        if not top.winfo_exists():
            return
        if state["total"]:
            bar["value"] = 100.0 * state["done"] / state["total"]
            label.configure(text="Downloading %s ...  %.1f / %.1f MB" % (
                info["asset_name"], state["done"] / 1e6, state["total"] / 1e6))
        top.after(200, refresh)

    def done(path, error):
        top.destroy()
        if error is not None:
            if not isinstance(error, InterruptedError):
                messagebox.showerror("Update", "Download failed:\n" + str(error) +
                                     "\n\nYou can download the update from\n" + info["page"], parent=root)
            return
        Install(root, path, info)

    refresh()
    _Run_In_Thread(root, lambda: Download(info["asset_url"], destination, progress,
                                          lambda: state["cancel"]), done)


def _Quit(root):
    try:
        root.quit()
        root.destroy()
    finally:
        os._exit(0)


def Install(root, path, info):
    try:
        if sys.platform == "win32":
            # Inno Setup installer: /RELAUNCH=1 reopens DLS GUI at the end. The installer waits for
            # this program to close (mutex), so the files can be replaced
            subprocess.Popen([path, "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/RELAUNCH=1"],
                             close_fds=True)
            _Quit(root)
        elif sys.platform == "darwin":
            subprocess.Popen(["open", path])
            messagebox.showinfo("Update", "In the window that opens drag DLS GUI into Applications "
                                "(replace the old version), then start DLS GUI again.\n\n"
                                "DLS GUI will now close.", parent=root)
            _Quit(root)
        else:
            Install_Deb(root, path)
    except Exception as error:
        messagebox.showerror("Update", "The update could not be installed:\n" + str(error) +
                             "\n\nThe file was downloaded in:\n" + path, parent=root)


def Install_Deb(root, path):
    os.chmod(os.path.dirname(path), 0o755)  # apt reads the package as user _apt
    os.chmod(path, 0o644)
    if not _Which("pkexec"):
        subprocess.Popen(["xdg-open", path])
        messagebox.showinfo("Update", "The package was downloaded in:\n" + path +
                            "\n\nInstall it with the software center or with\n"
                            "sudo apt install " + path, parent=root)
        return

    def install():
        return subprocess.run(["pkexec", "apt-get", "install", "-y", "--allow-downgrades", path],
                              capture_output=True, text=True)

    def done(result, error):
        if error is not None or result.returncode != 0:
            detail = str(error) if error is not None else (result.stderr or result.stdout)[-800:]
            messagebox.showerror("Update", "Installation failed:\n" + detail +
                                 "\n\nInstall it by hand with\nsudo apt install " + path, parent=root)
            return
        messagebox.showinfo("Update", "DLS GUI " + info["version"] + " was installed.\n"
                            "DLS GUI will now restart.", parent=root)
        subprocess.Popen(["/usr/bin/dls-gui"], start_new_session=True)
        _Quit(root)

    _Run_In_Thread(root, install, done, poll_ms=500)


def _Which(program):
    from shutil import which
    return which(program)


def Show_About(root):
    messagebox.showinfo("About DLS GUI",
                        "DLS GUI version " + __version__ + "\n\n"
                        "Original software: M. Salazar, H. Srivastav, A. Srivastava, S. Srivastava,\n"
                        "Soft Matter, 2023, 19, 6535-6544 (MIT license)\n\n"
                        "Updates: " + RELEASES_PAGE, parent=root)
