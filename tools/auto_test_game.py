import os, time, glob, subprocess, ctypes
from ctypes import wintypes
from PIL import Image

CFG_PATH = os.path.expanduser('~/Documents/Gaslamp Games/Dungeons of Dredmor/config.xml')
SHOTS_DIR = 'localization_ua/test_shots'
os.makedirs(SHOTS_DIR, exist_ok=True)

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32
user32.SetProcessDPIAware()

WM_MOUSEMOVE = 0x0200
WM_LBUTTONDOWN = 0x0201
WM_LBUTTONUP = 0x0202
WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
MK_LBUTTON = 0x0001

class RECT(ctypes.Structure):
    _fields_ = [('left', ctypes.c_long), ('top', ctypes.c_long), ('right', ctypes.c_long), ('bottom', ctypes.c_long)]

class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ('biSize', wintypes.DWORD), ('biWidth', ctypes.c_long), ('biHeight', ctypes.c_long),
        ('biPlanes', wintypes.WORD), ('biBitCount', wintypes.WORD), ('biCompression', wintypes.DWORD),
        ('biSizeImage', wintypes.DWORD), ('biXPelsPerMeter', ctypes.c_long), ('biYPelsPerMeter', ctypes.c_long),
        ('biClrUsed', wintypes.DWORD), ('biClrImportant', wintypes.DWORD),
    ]

def find_game_hwnd(pid):
    found = []
    @ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
    def enum_cb(hwnd, lparam):
        if user32.IsWindowVisible(hwnd):
            lpdw = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(lpdw))
            if lpdw.value == pid:
                r = RECT()
                user32.GetWindowRect(hwnd, ctypes.byref(r))
                if (r.right - r.left) > 300 and (r.bottom - r.top) > 200:
                    found.append(hwnd)
        return True
    user32.EnumWindows(enum_cb, 0)
    return found[0] if found else None

def grab_window(hwnd, out_path):
    r = RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    w, h = r.right - r.left, r.bottom - r.top
    hdc_win = user32.GetWindowDC(hwnd)
    hdc_mem = gdi32.CreateCompatibleDC(hdc_win)
    hbmp = gdi32.CreateCompatibleBitmap(hdc_win, w, h)
    old = gdi32.SelectObject(hdc_mem, hbmp)
    ok = user32.PrintWindow(hwnd, hdc_mem, 2)
    if not ok:
        ok = user32.PrintWindow(hwnd, hdc_mem, 0)
    bmi = BITMAPINFOHEADER()
    bmi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
    bmi.biWidth = w
    bmi.biHeight = -h
    bmi.biPlanes = 1
    bmi.biBitCount = 32
    buf = ctypes.create_string_buffer(w * h * 4)
    gdi32.GetDIBits(hdc_mem, hbmp, 0, h, buf, ctypes.byref(bmi), 0)
    gdi32.SelectObject(hdc_mem, old)
    gdi32.DeleteObject(hbmp)
    gdi32.DeleteDC(hdc_mem)
    user32.ReleaseDC(hwnd, hdc_win)
    Image.frombuffer('RGB', (w, h), buf, 'raw', 'BGRX', 0, 1).save(out_path)
    print(f'  Captured {out_path} ({w}x{h})')

def post_click(hwnd, cx, cy, delay=0.55):
    lp = (cy << 16) | (cx & 0xFFFF)
    user32.PostMessageW(hwnd, WM_MOUSEMOVE, 0, lp)
    time.sleep(0.08)
    user32.PostMessageW(hwnd, WM_LBUTTONDOWN, MK_LBUTTON, lp)
    time.sleep(0.08)
    user32.PostMessageW(hwnd, WM_LBUTTONUP, 0, lp)
    time.sleep(delay)

def post_hover(hwnd, cx, cy, delay=0.45):
    lp = (cy << 16) | (cx & 0xFFFF)
    user32.PostMessageW(hwnd, WM_MOUSEMOVE, 0, lp)
    time.sleep(delay)

def run_session(args, callback):
    proc = subprocess.Popen([os.path.abspath('Dungeons of Dredmor.exe')] + args, cwd=os.getcwd())
    try:
        hwnd = None
        for _ in range(40):
            time.sleep(0.4)
            if proc.poll() is not None:
                print(f'ERROR: exited early code={proc.returncode}')
                return False
            hwnd = find_game_hwnd(proc.pid)
            if hwnd: break
        if not hwnd:
            print('ERROR: window not found')
            return False
        time.sleep(2.2)
        callback(hwnd)
        alive = (proc.poll() is None)
        print(f'  Session alive at end: {alive}')
        return alive
    finally:
        if proc.poll() is None:
            proc.terminate()
            try: proc.wait(timeout=4)
            except: proc.kill()
        time.sleep(0.5)

dmps_before = set(glob.glob('*.dmp'))
orig_cfg = None
if os.path.exists(CFG_PATH):
    with open(CFG_PATH, 'rb') as f: orig_cfg = f.read()
    with open(CFG_PATH, 'wb') as f:
        f.write(orig_cfg.replace(b'name="useFullscreen" value="1"', b'name="useFullscreen" value="0"'))

try:
    # Session 1: Main Menu -> Achievements+ screen
    print('=== Session 1: Main Menu & Achievements ===')
    def test_menus(hwnd):
        grab_window(hwnd, f'{SHOTS_DIR}/m1_main_menu.png')
        # Click "Досягнення+" at client (790, 404)
        post_click(hwnd, 790, 404, 0.9)
        grab_window(hwnd, f'{SHOTS_DIR}/m2_achievements.png')
    run_session(['-no-initial-config', '-nosound', '-nomusic', '-res-1024'], test_menus)

    # Session 2: Level 1 Gameplay + Click ALL 6 HUD buttons (in 1024x768 client coords!)
    print('=== Session 2: Level 1 Gameplay & All HUD Windows ===')
    def test_gameplay(hwnd):
        grab_window(hwnd, f'{SHOTS_DIR}/g1_level1_fixed.png')
        # Click Герой (84, 678) and Сумка (139, 678) -> verify Сорт.! & Character Sheet
        post_click(hwnd, 84, 678, 0.5)
        post_click(hwnd, 139, 678, 0.5)
        grab_window(hwnd, f'{SHOTS_DIR}/g3_char_and_inv.png')
        # Close Герой & Сумка, open Вміння (194, 678) -> verify Книга вмінь & Очки вмінь:
        post_click(hwnd, 84, 678, 0.3)
        post_click(hwnd, 139, 678, 0.3)
        post_click(hwnd, 194, 678, 0.6)
        grab_window(hwnd, f'{SHOTS_DIR}/g5_skills.png')
        # Close Вміння, open Квести (250, 678)
        post_click(hwnd, 194, 678, 0.3)
        post_click(hwnd, 250, 678, 0.6)
        grab_window(hwnd, f'{SHOTS_DIR}/g6_quests.png')
        # Close Квести, open Крафт (304, 678)
        post_click(hwnd, 250, 678, 0.3)
        post_click(hwnd, 304, 678, 0.6)
        grab_window(hwnd, f'{SHOTS_DIR}/g4_crafting.png')
        # Open Меню (30, 678)
        post_click(hwnd, 30, 678, 0.6)
        grab_window(hwnd, f'{SHOTS_DIR}/g7_pause_menu.png')
    run_session(['-no-initial-config', '-nosound', '-nomusic', '-res-1024', '-player-random-build', '-player-name=Hero', '-player-difficulty=1'], test_gameplay)
finally:
    if orig_cfg is not None:
        with open(CFG_PATH, 'wb') as f: f.write(orig_cfg)
        print('Restored original config.xml')

new_dmps = sorted(set(glob.glob('*.dmp')) - dmps_before)
print(f'New crash dumps: {len(new_dmps)} -> {new_dmps}')
