"""The sound volume of Windows, for the speakers or headphones in use now."""
import ctypes
from ctypes import POINTER, c_float, c_int, c_uint32, c_void_p

import comtypes
from comtypes import COMMETHOD, GUID, HRESULT, IUnknown

from .safety import ToolError


def _skip(n):
    return [COMMETHOD([], HRESULT, f"unused{n}{i}") for i in range(n)]  # only their places in the list matter


class _Volume(IUnknown):
    _iid_ = GUID("{5CDF2C82-841E-4546-9722-0CF74078229A}")
    _methods_ = [*_skip(4), COMMETHOD([], HRESULT, "SetLevel", (["in"], c_float), (["in"], c_void_p)), *_skip(1), COMMETHOD([], HRESULT, "GetLevel", (["out"], POINTER(c_float))),
                 *[COMMETHOD([], HRESULT, f"channel{i}") for i in range(4)], COMMETHOD([], HRESULT, "SetMute", (["in"], c_int), (["in"], c_void_p))]


class _Device(IUnknown):
    _iid_ = GUID("{D666063F-1587-4E43-81F1-B948E807363F}")
    _methods_ = [COMMETHOD([], HRESULT, "Activate", (["in"], POINTER(GUID)), (["in"], c_uint32), (["in"], c_void_p), (["out"], POINTER(c_void_p)))]


class _Devices(IUnknown):
    _iid_ = GUID("{A95664D2-9614-4F35-A746-DE8DB63617E6}")
    _methods_ = [*_skip(1), COMMETHOD([], HRESULT, "GetDefault", (["in"], c_int), (["in"], c_int), (["out"], POINTER(POINTER(_Device))))]


def _speakers():
    comtypes.CoInitialize()
    try:
        device = comtypes.CoCreateInstance(GUID("{BCDE0395-E52F-467C-8E3D-C4579291692E}"), _Devices).GetDefault(0, 1)
        return ctypes.cast(device.Activate(ctypes.byref(_Volume._iid_), 1, None), POINTER(_Volume))
    except comtypes.COMError:
        raise ToolError("Windows has no speakers or headphones in use") from None


def level():
    return round(_speakers().GetLevel() * 100)


def set_level(percent):
    out = _speakers()
    out.SetLevel(percent / 100, None)
    if percent:
        out.SetMute(0, None)
