"""The Recycle Bin, the only way SOVA deletes anything. Nothing here can delete for good."""
import os
from pathlib import Path

import pythoncom
import win32com.client
from win32com.server.policy import DesignatedWrapPolicy
from win32com.shell import shell, shellcon

from .safety import NotVerified, ToolError, plain

QUIET = shellcon.FOF_ALLOWUNDO | shellcon.FOF_NOCONFIRMATION | shellcon.FOF_NOERRORUI | shellcon.FOF_SILENT | 0x00080000 | 0x00100000  # recycle on delete, and stop at the first failure
CAN_RECYCLE = 0x80  # TSF_DELETE_RECYCLE_IF_POSSIBLE
FAIL = -2147467259  # E_FAIL
BIN = 10  # its number in the Windows shell


class _Watch(DesignatedWrapPolicy):
    """Windows asks here before it deletes. Without room in the bin, or on a network drive, it would delete for good, so the answer is then no."""
    _com_interfaces_ = [shell.IID_IFileOperationProgressSink]
    _public_methods_ = ["StartOperations", "FinishOperations", "PreRenameItem", "PostRenameItem", "PreMoveItem", "PostMoveItem", "PreCopyItem", "PostCopyItem", "PreDeleteItem", "PostDeleteItem",
                        "PreNewItem", "PostNewItem", "UpdateProgress", "ResetTimer", "PauseTimer", "ResumeTimer"]

    def __init__(self):
        self._wrap_(self)
        self.refused = False

    def PreDeleteItem(self, flags, item):
        self.refused = not flags & CAN_RECYCLE
        return FAIL if self.refused else 0

    def __getattr__(self, name):
        if name in self._public_methods_:
            return lambda *a: 0
        raise AttributeError(name)


def put(path):
    """Move one file to the Recycle Bin."""
    pythoncom.CoInitialize()
    watch = _Watch()
    work = pythoncom.CoCreateInstance(shell.CLSID_FileOperation, None, pythoncom.CLSCTX_ALL, shell.IID_IFileOperation)
    work.SetOperationFlags(QUIET)
    item = shell.SHCreateItemFromParsingName(str(path), None, shell.IID_IShellItem)
    work.DeleteItem(item, pythoncom.WrapObject(watch, shell.IID_IFileOperationProgressSink))
    try:
        work.PerformOperations()
    except pythoncom.com_error:
        pass  # what counts is where the file is now
    if watch.refused:
        raise ToolError(f"Windows cannot put {plain(Path(path).name)} in the Recycle Bin, so SOVA left it alone")
    if os.path.lexists(path):
        raise ToolError(f"Windows did not delete {plain(Path(path).name)}. It may be open in another app")
    if not find(path):
        raise NotVerified(f"{plain(Path(path).name)} is gone, but SOVA cannot see it in the Recycle Bin")


def find(path):
    """Where Windows keeps the files that were deleted from this place, the last one first."""
    pythoncom.CoInitialize()
    path, found = Path(path), []
    for item in win32com.client.Dispatch("Shell.Application").NameSpace(BIN).Items():
        if str(item.ExtendedProperty("System.Recycle.DeletedFrom") or "").casefold() == str(path.parent).casefold() and Path(item.Path).suffix.casefold() == path.suffix.casefold():
            name = str(item.Name)  # Windows may hide the ending here
            if name.casefold() in (path.name.casefold(), path.stem.casefold()):
                found.append((item.ExtendedProperty("System.Recycle.DateDeleted"), Path(item.Path)))
    return [p for _, p in sorted(found, key=lambda f: f[0], reverse=True)]


def take_back(kept, path):
    """Put a file from the bin back in its old place. Never overwrites."""
    path.parent.mkdir(parents=True, exist_ok=True)
    os.rename(kept, path)
    note = kept.with_name("$I" + kept.name[2:])  # Windows' own note about this file. Without the file it would show as an empty entry
    if kept.name.startswith("$R"):
        note.unlink(missing_ok=True)
