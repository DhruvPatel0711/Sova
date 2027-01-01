"""Runs a worker of ours, and every program it starts, on a desktop that is never shown. Used for real programs (experiment 23).
The worker stands in a job, which all its programs join. If one visible window of the job shows on the user's own desktop, the whole job is ended at once. No key, mouse or clipboard is used."""
import subprocess
import sys
import time
import uuid


def windows(pids=None):
    """The visible windows on the desktop of the caller, front one first: all, or only those of these processes."""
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


def run(module, *args, seconds=600):
    """Runs `python -m module args` there. Returns (its exit code or None if it was ended, windows of ours seen on the user's desktop)."""
    import win32con
    import win32event
    import win32gui
    import win32job
    import win32process
    import win32service
    name = f"Sova{uuid.uuid4().hex}"  # its own for every run: two runs on one desktop once worked in each other's windows
    job = win32job.CreateJobObject(None, "")
    limit = win32job.QueryInformationJobObject(job, win32job.JobObjectExtendedLimitInformation)
    limit["BasicLimitInformation"]["LimitFlags"] = win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    win32job.SetInformationJobObject(job, win32job.JobObjectExtendedLimitInformation, limit)
    desktop, start = win32service.CreateDesktop(name, 0, win32con.GENERIC_ALL, None), win32process.STARTUPINFO()
    start.lpDesktop = name
    process, thread, *_ = win32process.CreateProcess(sys.executable, subprocess.list2cmdline([sys.executable, "-m", module, *map(str, args)]), None, None, False, win32con.CREATE_NO_WINDOW | win32con.CREATE_SUSPENDED, None, None, start)
    end, seen, code = time.monotonic() + seconds, [], None
    try:
        win32job.AssignProcessToJobObject(job, process)
        win32process.ResumeThread(thread)
        while not seen and time.monotonic() < end:
            if win32event.WaitForSingleObject(process, 30) != win32con.WAIT_TIMEOUT:
                code = win32process.GetExitCodeProcess(process)
                break
            seen = [f"{win32gui.GetWindowText(h)} [{win32gui.GetClassName(h)}]" for h in windows(set(win32job.QueryInformationJobObject(job, win32job.JobObjectBasicProcessIdList)))]
    finally:
        win32job.TerminateJobObject(job, 1)  # only what this run started is in the job
        desktop.CloseDesktop()
    return code, seen
