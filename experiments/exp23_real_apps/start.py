"""Do 7-Zip and LibreOffice start and stay on a desktop that is never shown? The user said yes to these two on 2027-01-01. No online call, no model, no file of the user's.
python -m experiments.exp23_real_apps.start [7zip writer calc]
The parent makes the desktop and starts a worker on it inside a job, which every program of the worker joins. Meanwhile it looks at the user's own desktop. One visible window of the job there, and the whole job is ended at once. No key, mouse or clipboard is used."""
import json
import subprocess
import sys
import tempfile
import time
import winreg
from pathlib import Path

NAME = "SovaReal"
OFFICE, ZIP = Path(r"C:\Program Files\LibreOffice\program"), Path(r"C:\Program Files\7-Zip\7zFM.exe")
ITEM = '<item oor:path="{}"><prop oor:name="{}" oor:op="fuse"><value>{}</value></prop></item>'
SETTINGS = [  # the program must not look for updates online, and no first-run window should cover the document
    ("/org.openoffice.Office.Jobs/Jobs/org.openoffice.Office.Jobs:Job['UpdateCheck']/Arguments", "AutoCheckEnabled", "false"),
    ("/org.openoffice.Office.Common/Misc", "ShowTipOfTheDay", "false"),
    ("/org.openoffice.Office.Common/Misc", "FirstRun", "false"),
    ("/org.openoffice.Office.Common/Misc", "CrashReport", "false"),
]


def profile(folder):
    """An empty LibreOffice profile of its own, so the user's is never read or changed. Returns the switch that selects it."""
    (folder / "user").mkdir(parents=True)
    (folder / "user/registrymodifications.xcu").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<oor:items xmlns:oor="http://openoffice.org/2001/registry" xmlns:xs="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">' + "".join(ITEM.format(*s) for s in SETTINGS) + "</oor:items>", encoding="utf-8")
    return f"-env:UserInstallation={folder.as_uri()}"


def command(app, folder):
    if app == "7zip":
        (folder / "files").mkdir()
        (folder / "files/Harbour list.txt").write_text("boats", encoding="utf-8")
        return [str(ZIP), str(folder / "files")]
    return [str(OFFICE / "soffice.exe"), profile(folder / f"profile_{app}"), "--norestore", "--nologo", "--nolockcheck", f"--{app}"]


def family(pid):
    """The process and all it started."""
    import win32com.client
    rows = [(p.ProcessId, p.ParentProcessId) for p in win32com.client.GetObject("winmgmts:").ExecQuery("SELECT ProcessId, ParentProcessId FROM Win32_Process")]
    out, more = {pid}, True
    while more:
        more = {c for c, p in rows if p in out} - out
        out |= more
    return out


def windows(pids=None):
    import win32gui
    import win32process
    for _ in range(50):
        out = []
        try:
            win32gui.EnumWindows(lambda h, _: out.append(h) if win32gui.IsWindowVisible(h) and (pids is None or win32process.GetWindowThreadProcessId(h)[1] in pids) else None, None)
            return out
        except win32gui.error:  # a window closed or opened while they were listed: look again
            pass
    return []


def worker(folder, apps):
    import pythoncom
    import pywinauto
    import win32gui
    pythoncom.CoInitialize()
    report = {}
    for app in apps:
        row, begin = report.setdefault(app, {}), time.monotonic()
        try:
            program = subprocess.Popen(command(app, folder))
            found = []
            while not found and time.monotonic() - begin < 60:
                time.sleep(0.3)
                found = [h for h in windows(family(program.pid)) if win32gui.GetWindowText(h)]
            row["seconds to a window"] = round(time.monotonic() - begin, 1)
            time.sleep(4)
            row["windows"] = [f"{win32gui.GetWindowText(h)} [{win32gui.GetClassName(h)}]" for h in windows(family(program.pid))]
            window = pywinauto.Desktop(backend="uia").window(handle=found[0]).wrapper_object()
            begin = time.monotonic()
            parts = [(e.element_info.control_type, e.element_info.name, e.element_info.automation_id) for e in window.descendants()]
            row["seconds to look"], row["parts"] = round(time.monotonic() - begin, 1), len(parts)
            row["list"] = [" | ".join(map(str, p)) for p in parts]
        except Exception as e:
            row["failed"] = f"{type(e).__name__}: {e}"[:300]
        (folder / "report.json").write_text(json.dumps(report), encoding="utf-8")


def saved(path=r"Software\7-Zip"):
    """What 7-Zip keeps in the registry, to see afterwards that it is as it was."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as k:
            keys, values, _ = winreg.QueryInfoKey(k)
            return [(path, *winreg.EnumValue(k, i)) for i in range(values)] + [v for i in range(keys) for v in saved(path + "\\" + winreg.EnumKey(k, i))]
    except FileNotFoundError:
        return []


def main(apps):
    import win32api
    import win32clipboard
    import win32con
    import win32event
    import win32gui
    import win32job
    import win32process
    import win32service
    before = saved(), win32clipboard.GetClipboardSequenceNumber()
    job = win32job.CreateJobObject(None, "")
    limit = win32job.QueryInformationJobObject(job, win32job.JobObjectExtendedLimitInformation)
    limit["BasicLimitInformation"]["LimitFlags"] = win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    win32job.SetInformationJobObject(job, win32job.JobObjectExtendedLimitInformation, limit)
    pids = lambda: set(win32job.QueryInformationJobObject(job, win32job.JobObjectBasicProcessIdList))
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
        folder, seen, begin = Path(t), set(), time.monotonic()
        desktop, start = win32service.CreateDesktop(NAME, 0, win32con.GENERIC_ALL, None), win32process.STARTUPINFO()
        start.lpDesktop = NAME
        process, thread, *_ = win32process.CreateProcess(sys.executable, subprocess.list2cmdline([sys.executable, "-m", __spec__.name, "worker", t, *apps]), None, None, False, win32con.CREATE_NO_WINDOW | win32con.CREATE_SUSPENDED, None, None, start)
        try:
            win32job.AssignProcessToJobObject(job, process)
            win32process.ResumeThread(thread)
            while win32event.WaitForSingleObject(process, 30) == win32con.WAIT_TIMEOUT and time.monotonic() - begin < 240:
                if seen := {f"{win32gui.GetWindowText(h)} [{win32gui.GetClassName(h)}]" for h in windows(pids())}:
                    break
        finally:
            win32job.TerminateJobObject(job, 1)  # only what this run started is in the job
        time.sleep(1)
        done = folder / "report.json"
        print(done.read_text(encoding="utf-8") if done.exists() else '{"worker": "no report"}')
        print("seen on the user's desktop:", sorted(seen) or "none", "| left running:", len(pids()), "| 7-Zip settings changed:", saved() != before[0], "| clipboard changed (the user may have):", win32clipboard.GetClipboardSequenceNumber() != before[1], f"| {time.monotonic() - begin:.0f} s", file=sys.stderr)
        desktop.CloseDesktop()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    worker(Path(sys.argv[2]), sys.argv[3:]) if sys.argv[1:2] == ["worker"] else main(sys.argv[1:] or ["7zip", "writer", "calc"])
