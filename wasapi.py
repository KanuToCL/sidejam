"""Windows endpoint identities. Caller owns the COM apartment and PortAudio."""

from contextlib import contextmanager
import ctypes as ct
from functools import lru_cache
from uuid import UUID

from audio_io import sd


def _call(obj, slot, signature, *args):
    """Call a Windows SDK mmdeviceapi.h method, including IUnknown's 3 slots."""
    table = ct.cast(obj, ct.POINTER(ct.POINTER(ct.c_void_p)))[0]
    method = ct.WINFUNCTYPE(ct.c_long, ct.c_void_p, *signature)(table[slot])
    hr = method(obj, *args)
    if hr < 0:
        raise ct.WinError(hr)


@contextmanager
def _owned():
    ptr = ct.c_void_p()
    try:
        yield ptr
    finally:
        if ptr:
            _call(ptr, 2, ())  # IUnknown::Release


def _id(device):
    name = ct.c_void_p()
    _call(device, 5, (ct.c_void_p,), ct.byref(name))  # IMMDevice::GetId
    try:
        return ct.wstring_at(name)
    finally:
        ct.windll.ole32.CoTaskMemFree(name)


def active_endpoints():
    """Get connected input and output IDs without opening a stream."""
    clsid = UUID("bcde0395-e52f-467c-8e3d-c4579291692e").bytes_le
    iid = UUID("a95664d2-9614-4f35-a746-de8db63617e6").bytes_le
    with _owned() as enumerator, _owned() as collection:
        # CLSCTX_INPROC_SERVER, IMMDeviceEnumerator
        ct.oledll.ole32.CoCreateInstance(clsid, None, 1, iid, ct.byref(enumerator))
        # EnumAudioEndpoints(eAll, DEVICE_STATE_ACTIVE)
        _call(
            enumerator,
            3,
            (ct.c_int, ct.c_uint, ct.c_void_p),
            2,
            1,
            ct.byref(collection),
        )
        count = ct.c_uint()
        _call(collection, 3, (ct.c_void_p,), ct.byref(count))
        ids = set()
        for i in range(count.value):
            with _owned() as device:
                _call(collection, 4, (ct.c_uint, ct.c_void_p), i, ct.byref(device))
                ids.add(_id(device))
        return frozenset(ids)


@lru_cache(maxsize=1)
def _get_device():
    # sounddevice 0.5.5 bundles the function but doesn't expose it in CFFI.
    get = ct.CDLL(sd._libname).PaWasapi_GetIMMDevice
    get.argtypes = (ct.c_int, ct.POINTER(ct.c_void_p))
    get.restype = ct.c_int
    return get


def endpoint_id(index):
    """Read the borrowed IMMDevice before the next PortAudio rescan."""
    device = ct.c_void_p()
    if _get_device()(index, ct.byref(device)) or not device:
        raise OSError("Audio device disconnected during refresh. Please retry.")
    return _id(device)
