"""
Gestionnaire natif Windows de raccourcis globaux (RegisterHotKey) & événements système.
- Immunisé contre le blocage de la touche Win après Win+L (contrairement à WH_KEYBOARD_LL).
- Immunisé contre le décrochage silencieux des hooks au réveil de mise en veille / fermeture capot.
- Écoute WM_WTSSESSION_CHANGE (verrouillage / déverrouillage), WM_POWERBROADCAST (veille / réveil)
  et TaskbarCreated pour réarmer automatiquement les raccourcis, le micro et l'icône System Tray.
- 0 % CPU au repos (bloqué sur GetMessageW).
"""
import sys
import time
import ctypes
from ctypes import wintypes
import threading
import hud_win32 as W

IS_WIN32 = W.IS_WIN32

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
MOD_NOREPEAT = 0x4000

WM_DESTROY = 0x0002
WM_POWERBROADCAST = 0x0218
WM_WTSSESSION_CHANGE = 0x02B1
WM_HOTKEY = 0x0312
WM_APP_SYNC = 0x8010
WM_APP_REARM = 0x8011
WM_APP_QUIT = 0x8012

PBT_APMSUSPEND = 0x0004
PBT_APMRESUMESUSPEND = 0x0007
PBT_APMRESUMEAUTOMATIC = 0x0012
WTS_SESSION_LOCK = 0x0007
WTS_SESSION_UNLOCK = 0x0008
NOTIFY_FOR_THIS_SESSION = 0

_MOD_MAP = {
    'ctrl': MOD_CONTROL, 'control': MOD_CONTROL, 'left ctrl': MOD_CONTROL, 'right ctrl': MOD_CONTROL,
    'alt': MOD_ALT, 'left alt': MOD_ALT, 'right alt': MOD_ALT, 'alt gr': MOD_ALT,
    'shift': MOD_SHIFT, 'maj': MOD_SHIFT, 'left shift': MOD_SHIFT, 'right shift': MOD_SHIFT,
    'win': MOD_WIN, 'windows': MOD_WIN, 'left windows': MOD_WIN, 'right windows': MOD_WIN,
}

_VK_MAP = {
    'space': 0x20, 'espace': 0x20, 'tab': 0x09, 'enter': 0x0D, 'return': 0x0D,
    'esc': 0x1B, 'escape': 0x1B, 'backspace': 0x08, 'delete': 0x2E, 'suppr': 0x2E,
    'insert': 0x2D, 'inser': 0x2D, 'home': 0x24, 'end': 0x23, 'fin': 0x23,
    'page up': 0x21, 'page_up': 0x21, 'pgup': 0x21,
    'page down': 0x22, 'page_down': 0x22, 'pgdn': 0x22,
    'up': 0x26, 'down': 0x28, 'left': 0x25, 'right': 0x27,
    'pause': 0x13, 'scroll lock': 0x91, 'print screen': 0x2C, 'caps lock': 0x14,
}
for _i in range(1, 25):
    _VK_MAP[f'f{_i}'] = 0x6F + _i
for _i in range(10):
    _VK_MAP[str(_i)] = 0x30 + _i
    _VK_MAP[f'num {_i}'] = 0x60 + _i
for _c in range(ord('a'), ord('z') + 1):
    _VK_MAP[chr(_c)] = ord(chr(_c).upper())

if IS_WIN32:
    user32, kernel32 = W.user32, W.kernel32
    wtsapi32 = ctypes.windll.wtsapi32
    user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
    user32.RegisterHotKey.restype = wintypes.BOOL
    user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.RegisterWindowMessageW.argtypes = [wintypes.LPCWSTR]
    user32.RegisterWindowMessageW.restype = wintypes.UINT
    wtsapi32.WTSRegisterSessionNotification.argtypes = [wintypes.HWND, wintypes.DWORD]
    wtsapi32.WTSUnRegisterSessionNotification.argtypes = [wintypes.HWND]


def parse_hotkey(hotkey_str):
    """Convertit 'ctrl+shift+space' ou 'f2' en (modifiers, vk_code), ou None si exotique."""
    parts = [p.strip().lower() for p in (hotkey_str or '').split('+') if p.strip()]
    if not parts:
        return None
    mods, vk = 0, None
    for part in parts:
        if part in _MOD_MAP and len(parts) > 1:
            mods |= _MOD_MAP[part]
        elif part in _VK_MAP:
            vk = _VK_MAP[part]
        else:
            return None
    return (mods, vk) if vk is not None else None


class WinHotkeyManager:
    """Gestionnaire persistant de raccourcis noyau Win32 + réarmement automatique après veille/Win+L."""

    def __init__(self, on_resume=None, on_suspend=None, on_taskbar=None):
        self._on_resume = on_resume
        self._on_suspend = on_suspend
        self._on_taskbar = on_taskbar
        self._lock = threading.Lock()
        self._ready = threading.Event()
        self._hwnd = None
        self._wm_taskbar = 0
        self._wndproc_ref = None
        self._last_resume_ts = 0.0

        self._desired = {}     # slot -> (hotkey_str, callback)
        self._registered = {}  # slot -> (hk_id | None, hotkey_str, kb_handle | None)
        self._id_to_cb = {}    # hk_id -> callback
        self._next_id = 100

        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()
        self._ready.wait(timeout=3.0)

    def set_hotkey(self, slot, hotkey_str, callback):
        """Enregistre ou met à jour un raccourci nommé ('dictation', 'call', ...)."""
        clean = (hotkey_str or '').strip().lower()
        with self._lock:
            if clean:
                self._desired[slot] = (clean, callback)
            else:
                self._desired.pop(slot, None)
        if self._hwnd:
            user32.PostMessageW(self._hwnd, WM_APP_SYNC, 0, 0)

    def rearm_all(self):
        """Force le réenregistrement complet des raccourcis (ex. après veille ou déverrouillage)."""
        if self._hwnd:
            user32.PostMessageW(self._hwnd, WM_APP_REARM, 0, 0)

    def close(self):
        if self._hwnd:
            user32.PostMessageW(self._hwnd, WM_APP_QUIT, 0, 0)

    def _clear_slot(self, slot):
        prev = self._registered.pop(slot, None)
        if not prev:
            return
        hk_id, _, kb_handle = prev
        if hk_id is not None and self._hwnd:
            try: user32.UnregisterHotKey(self._hwnd, hk_id)
            except Exception: pass
            self._id_to_cb.pop(hk_id, None)
        if kb_handle is not None:
            try:
                import keyboard
                keyboard.remove_hotkey(kb_handle)
            except Exception:
                pass

    def _apply_hotkeys(self, force=False):
        with self._lock:
            desired = dict(self._desired)
        for slot in list(self._registered.keys()):
            if slot not in desired or force:
                self._clear_slot(slot)
        # Nettoyer tout modificateur éventuellement coincé dans keyboard (si fallback utilisé)
        if force:
            try:
                import keyboard
                keyboard._pressed_events.clear()
            except Exception:
                pass

        for slot, (hk_str, cb) in desired.items():
            cur = self._registered.get(slot)
            if not force and cur and cur[1] == hk_str:
                if cur[0] is not None:
                    self._id_to_cb[cur[0]] = cb
                continue
            self._clear_slot(slot)

            parsed = parse_hotkey(hk_str)
            if IS_WIN32 and parsed is not None and self._hwnd:
                mods, vk = parsed
                hk_id = self._next_id
                self._next_id += 1
                if user32.RegisterHotKey(self._hwnd, hk_id, mods | MOD_NOREPEAT, vk):
                    self._registered[slot] = (hk_id, hk_str, None)
                    self._id_to_cb[hk_id] = cb
                    continue

            # Fallback automatique via keyboard uniquement si touche exotique ou déjà réservée
            try:
                import keyboard
                kb_handle = keyboard.add_hotkey(hk_str, cb)
                self._registered[slot] = (None, hk_str, kb_handle)
            except Exception as exc:
                print(f"⚠️ [Hotkeys] Impossible d'enregistrer [{hk_str}] ({slot}) : {exc}")

    def _trigger_resume(self, reason):
        now = time.monotonic()
        if now - self._last_resume_ts < 1.5:
            return
        self._last_resume_ts = now
        self._apply_hotkeys(force=True)
        if self._on_resume:
            threading.Thread(target=self._on_resume, args=(reason,), daemon=True).start()

    def _run_loop(self):
        if not IS_WIN32:
            self._ready.set()
            return
        hinst = kernel32.GetModuleHandleW(None)
        cls_name = f'SodioHotkeyHost_{id(self)}'
        self._wm_taskbar = user32.RegisterWindowMessageW('TaskbarCreated')

        def _wndproc(hwnd, msg, wparam, lparam):
            if msg == WM_HOTKEY:
                cb = self._id_to_cb.get(int(wparam))
                if cb:
                    threading.Thread(target=cb, daemon=True).start()
                return 0
            if msg == WM_APP_SYNC:
                self._apply_hotkeys(force=False)
                return 0
            if msg == WM_APP_REARM:
                self._apply_hotkeys(force=True)
                return 0
            if msg == WM_WTSSESSION_CHANGE:
                if wparam == WTS_SESSION_UNLOCK:
                    self._trigger_resume('Déverrouillage session (Win+L)')
                elif wparam == WTS_SESSION_LOCK and self._on_suspend:
                    threading.Thread(target=self._on_suspend, args=('Verrouillage session',), daemon=True).start()
                return 0
            if msg == WM_POWERBROADCAST:
                if wparam in (PBT_APMRESUMEAUTOMATIC, PBT_APMRESUMESUSPEND):
                    self._trigger_resume('Reprise après mise en veille')
                elif wparam == PBT_APMSUSPEND and self._on_suspend:
                    threading.Thread(target=self._on_suspend, args=('Mise en veille PC',), daemon=True).start()
                return 0
            if self._wm_taskbar and msg == self._wm_taskbar:
                if self._on_taskbar:
                    threading.Thread(target=self._on_taskbar, daemon=True).start()
                return 0
            if msg == WM_APP_QUIT:
                for slot in list(self._registered.keys()):
                    self._clear_slot(slot)
                wtsapi32.WTSUnRegisterSessionNotification(hwnd)
                user32.DestroyWindow(hwnd)
                return 0
            if msg == WM_DESTROY:
                user32.PostQuitMessage(0)
                return 0
            return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

        try:
            self._wndproc_ref = W.WNDPROC(_wndproc)
            wc = W.WNDCLASSEXW()
            wc.cbSize = ctypes.sizeof(W.WNDCLASSEXW)
            wc.lpfnWndProc = self._wndproc_ref
            wc.hInstance = hinst
            wc.lpszClassName = cls_name
            user32.RegisterClassExW(ctypes.byref(wc))

            # Fenêtre top-level invisible (nécessaire pour recevoir WTS, Power & TaskbarCreated)
            self._hwnd = user32.CreateWindowExW(
                0, cls_name, 'SodioHotkeys', 0, 0, 0, 0, 0, None, None, hinst, None
            )
            wtsapi32.WTSRegisterSessionNotification(self._hwnd, NOTIFY_FOR_THIS_SESSION)
            self._ready.set()
            self._apply_hotkeys(force=False)

            msg = wintypes.MSG()
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                user32.DispatchMessageW(ctypes.byref(msg))
        except Exception as exc:
            print(f"⚠️ [Hotkeys] Erreur boucle système : {exc}")
            self._ready.set()
        finally:
            self._hwnd = None
