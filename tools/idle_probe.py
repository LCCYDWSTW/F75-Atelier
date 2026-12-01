import ctypes, time
from ctypes import wintypes as w
class LII(ctypes.Structure):
    _fields_ = [('cbSize', w.UINT), ('dwTime', w.DWORD)]
u = ctypes.WinDLL('user32', use_last_error=True)
k = ctypes.WinDLL('kernel32', use_last_error=True)
k.GetTickCount.restype = w.DWORD
def idle():
    x = LII(); x.cbSize = ctypes.sizeof(LII)
    u.GetLastInputInfo(ctypes.byref(x))
    return (k.GetTickCount() - x.dwTime) & 0xFFFFFFFF
start = time.time()
min_idle = 10**9
events = []
while time.time() - start < 25:
    v = idle()
    min_idle = min(min_idle, v)
    if v < 700:
        events.append((round(time.time()-start,1), v))
    time.sleep(0.2)
print('25 秒内系统最小空闲时间 %d ms，检测到输入活动 %d 次' % (min_idle, len(events)))
for e in events[:10]:
    print('   t=%.1fs idle=%dms' % e)
