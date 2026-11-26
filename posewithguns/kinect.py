"""Minimal ctypes binding to libfreenect_sync (no python3-freenect package on Ubuntu 22.04)."""
import ctypes as C, numpy as np
L = C.CDLL("libfreenect_sync.so.0.5")
# formats (libfreenect.h): VIDEO_RGB=0, VIDEO_IR_8BIT=2; DEPTH_11BIT=0, DEPTH_REGISTERED=4, DEPTH_MM=5
L.freenect_sync_get_video.argtypes = [C.POINTER(C.c_void_p), C.POINTER(C.c_uint32), C.c_int, C.c_int]
L.freenect_sync_get_depth.argtypes = [C.POINTER(C.c_void_p), C.POINTER(C.c_uint32), C.c_int, C.c_int]
L.freenect_sync_set_tilt_degs.argtypes = [C.c_int, C.c_int]
L.freenect_sync_set_led.argtypes = [C.c_int, C.c_int]
def video(idx=0, fmt=0):
    p, ts = C.c_void_p(), C.c_uint32()
    if L.freenect_sync_get_video(C.byref(p), C.byref(ts), idx, fmt): return None, None
    a = np.ctypeslib.as_array(C.cast(p, C.POINTER(C.c_uint8)), shape=(480, 640, 3) if fmt == 0 else (480, 640))
    return a.copy(), ts.value
def depth(idx=0, fmt=5):
    p, ts = C.c_void_p(), C.c_uint32()
    if L.freenect_sync_get_depth(C.byref(p), C.byref(ts), idx, fmt): return None, None
    return np.ctypeslib.as_array(C.cast(p, C.POINTER(C.c_uint16)), shape=(480, 640)).copy(), ts.value
def stop(): L.freenect_sync_stop()


class _Tilt(C.Structure):
    _fields_ = [("ax", C.c_int16), ("ay", C.c_int16), ("az", C.c_int16), ("tilt_angle", C.c_int8), ("tilt_status", C.c_int)]


L.freenect_sync_get_tilt_state.argtypes = [C.POINTER(C.POINTER(_Tilt)), C.c_int]
_RAW = C.CDLL("libfreenect.so.0.5")
_RAW.freenect_get_mks_accel.argtypes = [C.POINTER(_Tilt), C.POINTER(C.c_double), C.POINTER(C.c_double), C.POINTER(C.c_double)]


def accel(idx=0):
    """Gravity vector (m/s^2) from the Kinect accelerometer, or None."""
    st = C.POINTER(_Tilt)()
    if L.freenect_sync_get_tilt_state(C.byref(st), idx):
        return None
    x, y, z = C.c_double(), C.c_double(), C.c_double()
    _RAW.freenect_get_mks_accel(st, C.byref(x), C.byref(y), C.byref(z))
    return (x.value, y.value, z.value), st.contents.tilt_angle


def upside_down(idx=0):
    """True if the Kinect hangs upside down (gravity along -y of the sensor), None if unknown."""
    a = accel(idx)
    if a is None:
        return None
    return a[0][1] < -4.0
