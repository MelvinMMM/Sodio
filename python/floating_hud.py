"""
Module HUD Flottant (Pilule Dynamique transparente) pour Sodio (Sonic-Audio).
Fenêtre native Win32 Layered (per-pixel alpha) sans Tkinter :
- Rouge (#FF3B30) : écoute active avec pastille pulsante et ondes réactives à la voix.
- Jaune/Or (#FFD700) : transcription IA en cours avec onde dorée fluide.
- 0 % CPU au repos (bloqué sur GetMessageW sans polling), click-through, zéro vol de focus.
"""
import time
import ctypes
from ctypes import wintypes
import threading
import hud_win32 as W
from hud_renderer import HudRenderer


class FloatingHUD:
    """Pilule flottante transparente réactive à la voix et à l'état IA."""

    def __init__(self, enabled=True, level_provider=None):
        self.enabled = enabled
        self._level_provider = level_provider
        self._lock = threading.Lock()
        self._ready = threading.Event()
        self._hwnd = None
        self._thread = None

        self._desired, self._mode = 'hidden', 'recording'
        self._visible = self._timer_on = False
        self._alpha = self._phase = self._smooth_level = self._last_tick = 0.0
        self._renderer = self._screen_dc = self._mem_dc = None
        self._hbmp = self._old_bmp = self._bits = self._wndproc_ref = None
        self._pos = (0, 0)

        if self.enabled and W.IS_WIN32:
            self._start_thread()

    def _start_thread(self):
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return
            self._ready.clear()
            self._thread = threading.Thread(target=self._run_ui, daemon=True)
            self._thread.start()

    def _compute_position(self, width, height):
        rect = wintypes.RECT()
        if W.user32.SystemParametersInfoW(W.SPI_GETWORKAREA, 0, ctypes.byref(rect), 0):
            x = rect.left + (rect.right - rect.left - width) // 2
            y = rect.bottom - height - int(round(18 * self._renderer.scale))
            return x, max(rect.top + 8, y)
        return 400, 600

    def _init_surface(self):
        self._renderer = HudRenderer(scale=W.get_dpi_scale())
        w, h = self._renderer.width, self._renderer.height
        self._screen_dc = W.user32.GetDC(None)
        self._mem_dc = W.gdi32.CreateCompatibleDC(self._screen_dc)

        bmi = W.BITMAPINFO()
        bmi.bmiHeader.biSize = ctypes.sizeof(W.BITMAPINFOHEADER)
        bmi.bmiHeader.biWidth = w
        bmi.bmiHeader.biHeight = -h  # top-down DIB
        bmi.bmiHeader.biPlanes = 1
        bmi.bmiHeader.biBitCount = 32
        bmi.bmiHeader.biCompression = W.BI_RGB
        bits_ptr = ctypes.c_void_p()
        self._hbmp = W.gdi32.CreateDIBSection(
            self._mem_dc, ctypes.byref(bmi), W.DIB_RGB_COLORS, ctypes.byref(bits_ptr), None, 0
        )
        self._bits = bits_ptr.value
        self._old_bmp = W.gdi32.SelectObject(self._mem_dc, self._hbmp)

    def _free_surface(self):
        if self._mem_dc and self._old_bmp:
            W.gdi32.SelectObject(self._mem_dc, self._old_bmp)
        if self._hbmp:
            W.gdi32.DeleteObject(self._hbmp)
        if self._mem_dc:
            W.gdi32.DeleteDC(self._mem_dc)
        if self._screen_dc:
            W.user32.ReleaseDC(None, self._screen_dc)
        self._old_bmp = self._hbmp = self._mem_dc = self._screen_dc = None

    def _present(self, opacity):
        if not self._hwnd or not self._bits:
            return False
        w, h = self._renderer.width, self._renderer.height
        bgra = self._renderer.render_bgra_bytes(self._mode, self._phase, self._smooth_level)
        ctypes.memmove(self._bits, bgra, len(bgra))
        pt_dst = wintypes.POINT(self._pos[0], self._pos[1])
        pt_src = wintypes.POINT(0, 0)
        sz = wintypes.SIZE(w, h)
        blend = W.BLENDFUNCTION(
            W.AC_SRC_OVER, 0, max(0, min(255, int(round(opacity * 255)))), W.AC_SRC_ALPHA
        )
        return bool(W.user32.UpdateLayeredWindow(
            self._hwnd, self._screen_dc, ctypes.byref(pt_dst), ctypes.byref(sz),
            self._mem_dc, ctypes.byref(pt_src), 0, ctypes.byref(blend), W.ULW_ALPHA,
        ))

    def _sync_state(self):
        with self._lock:
            desired = self._desired
        if desired in ('recording', 'call', 'processing'):
            self._mode = desired
            if not self._visible:
                self._pos = self._compute_position(self._renderer.width, self._renderer.height)
                self._alpha = 0.05
                self._smooth_level = 0.0
                self._last_tick = time.perf_counter()
                self._present(self._alpha)
                W.user32.SetWindowPos(
                    self._hwnd, W.HWND_TOPMOST, self._pos[0], self._pos[1], 0, 0,
                    W.SWP_NOSIZE | W.SWP_NOACTIVATE,
                )
                W.user32.ShowWindow(self._hwnd, W.SW_SHOWNOACTIVATE)
                self._visible = True
            if not self._timer_on:
                W.user32.SetTimer(self._hwnd, W.TIMER_ID, 33, None)
                self._timer_on = True
        elif self._visible and not self._timer_on:
            self._last_tick = time.perf_counter()
            W.user32.SetTimer(self._hwnd, W.TIMER_ID, 33, None)
            self._timer_on = True

    def _on_tick(self):
        now = time.perf_counter()
        dt = min(0.08, max(0.005, now - self._last_tick))
        self._last_tick = now
        self._phase += dt

        with self._lock:
            desired = self._desired

        if desired in ('recording', 'call', 'processing'):
            self._mode = desired
            self._alpha = min(1.0, self._alpha + dt / 0.11)
        else:
            self._alpha = max(0.0, self._alpha - dt / 0.14)

        if self._mode in ('recording', 'call') and self._level_provider:
            try:
                raw = float(self._level_provider())
            except Exception:
                raw = 0.0
            factor = 0.45 if raw > self._smooth_level else 0.18
            self._smooth_level += (raw - self._smooth_level) * factor
        else:
            self._smooth_level *= 0.80

        if self._alpha <= 0.01 and desired == 'hidden':
            if self._timer_on:
                W.user32.KillTimer(self._hwnd, W.TIMER_ID)
                self._timer_on = False
            if self._visible:
                W.user32.ShowWindow(self._hwnd, W.SW_HIDE)
                self._visible = False
            return

        self._present(self._alpha)

    def _run_ui(self):
        try:
            self._init_surface()
            hinst = W.kernel32.GetModuleHandleW(None)
            cls_name = f'SodioHudPill_{id(self)}'

            def _wndproc(hwnd, msg, wparam, lparam):
                if msg == W.WM_APP_SYNC:
                    self._sync_state()
                    return 0
                if msg == W.WM_TIMER:
                    self._on_tick()
                    return 0
                if msg == W.WM_APP_CLOSE:
                    if self._timer_on:
                        W.user32.KillTimer(hwnd, W.TIMER_ID)
                        self._timer_on = False
                    W.user32.DestroyWindow(hwnd)
                    return 0
                if msg == W.WM_DESTROY:
                    W.user32.PostQuitMessage(0)
                    return 0
                return W.user32.DefWindowProcW(hwnd, msg, wparam, lparam)

            self._wndproc_ref = W.WNDPROC(_wndproc)
            wc = W.WNDCLASSEXW()
            wc.cbSize = ctypes.sizeof(W.WNDCLASSEXW)
            wc.lpfnWndProc = self._wndproc_ref
            wc.hInstance = hinst
            wc.lpszClassName = cls_name
            W.user32.RegisterClassExW(ctypes.byref(wc))

            ex = (W.WS_EX_LAYERED | W.WS_EX_TRANSPARENT | W.WS_EX_TOPMOST
                  | W.WS_EX_TOOLWINDOW | W.WS_EX_NOACTIVATE)
            self._hwnd = W.user32.CreateWindowExW(
                ex, cls_name, 'SodioHUD', W.WS_POPUP,
                0, 0, self._renderer.width, self._renderer.height,
                None, None, hinst, None,
            )
            self._ready.set()
            if self._desired != 'hidden':
                self._sync_state()

            msg = wintypes.MSG()
            while W.user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                W.user32.DispatchMessageW(ctypes.byref(msg))
        except Exception as exc:
            print(f"⚠️ [HUD] Erreur fenêtre flottante : {exc}")
            self._ready.set()
        finally:
            self._free_surface()
            self._hwnd = None

    def _set_state(self, state):
        if not W.IS_WIN32:
            return
        if state != 'hidden' and not self.enabled:
            return
        if state != 'hidden' and (self._thread is None or not self._thread.is_alive()):
            self._start_thread()
            self._ready.wait(timeout=1.5)
        with self._lock:
            self._desired = state
        if self._hwnd:
            W.user32.PostMessageW(self._hwnd, W.WM_APP_SYNC, 0, 0)

    def show_recording(self):
        """Affiche la pilule rouge réactive à la voix (dictée rapide)."""
        self._set_state('recording')

    def show_call_recording(self):
        """Affiche la pilule cyan réactive (écoute Appel / Son PC)."""
        self._set_state('call')

    def show_processing(self):
        """Bascule la pilule en jaune/or animé (transcription IA en cours)."""
        self._set_state('processing')

    def hide(self):
        """Masque la pilule avec un fondu doux."""
        self._set_state('hidden')

    def close(self):
        """Ferme proprement la fenêtre Win32 à l'arrêt de Sodio."""
        if W.IS_WIN32 and self._hwnd:
            W.user32.PostMessageW(self._hwnd, W.WM_APP_CLOSE, 0, 0)
