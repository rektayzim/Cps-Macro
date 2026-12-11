"""
CPS Macro - Sol Tık Basılı Tutma (Hold-to-Click) Otomatik Tıklayıcı
Sıfır harici bağımlılık: Python 3 + tkinter + Win32 API (ctypes)
"""

from __future__ import annotations

import ctypes
from ctypes import wintypes
import json
import os
import random
import sys
import threading
import time
import tkinter as tk
from tkinter import ttk
from collections import deque

# ---------------------------------------------------------------------------
# Win32 API Sabitleri ve Yapıları
# ---------------------------------------------------------------------------
user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

WH_MOUSE_LL = 14
WH_KEYBOARD_LL = 13

WM_LBUTTONDOWN = 0x0201
WM_LBUTTONUP = 0x0202
WM_KEYDOWN = 0x0100
WM_SYSKEYDOWN = 0x0104
WM_QUIT = 0x0012

LLMHF_INJECTED = 0x00000001
LLMHF_LOWER_IL_INJECTED = 0x00000002

INPUT_MOUSE = 0
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004

ULONG_PTR = ctypes.c_size_t
LRESULT = ctypes.c_ssize_t


class POINT(ctypes.Structure):
    _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG)]


class MSLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [
        ("pt", POINT),
        ("mouseData", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [
        ("vkCode", wintypes.DWORD),
        ("scanCode", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class _INPUT_UNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT)]


class INPUT(ctypes.Structure):
    _anonymous_ = ("_u",)
    _fields_ = [("type", wintypes.DWORD), ("_u", _INPUT_UNION)]


HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)

user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD]
user32.SetWindowsHookExW.restype = wintypes.HHOOK

user32.CallNextHookEx.argtypes = [wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
user32.CallNextHookEx.restype = LRESULT

user32.UnhookWindowsHookEx.argtypes = [wintypes.HHOOK]
user32.UnhookWindowsHookEx.restype = wintypes.BOOL

user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
user32.GetMessageW.restype = wintypes.BOOL

user32.PostThreadMessageW.argtypes = [wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.PostThreadMessageW.restype = wintypes.BOOL

user32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
user32.SendInput.restype = wintypes.UINT

user32.GetForegroundWindow.argtypes = []
user32.GetForegroundWindow.restype = wintypes.HWND

user32.WindowFromPoint.argtypes = [POINT]
user32.WindowFromPoint.restype = wintypes.HWND

user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
user32.GetAncestor.restype = wintypes.HWND
GA_ROOT = 2

user32.GetCursorPos.argtypes = [ctypes.POINTER(POINT)]
user32.GetCursorPos.restype = wintypes.BOOL

kernel32.GetCurrentThreadId.argtypes = []
kernel32.GetCurrentThreadId.restype = wintypes.DWORD

# Yaygın Virtual-Key isimleri
VK_NAMES = {
    0x70: "F1", 0x71: "F2", 0x72: "F3", 0x73: "F4",
    0x74: "F5", 0x75: "F6", 0x76: "F7", 0x77: "F8",
    0x78: "F9", 0x79: "F10", 0x7A: "F11", 0x7B: "F12",
    0x14: "CapsLock", 0x09: "Tab", 0x20: "Space",
    0x2D: "Insert", 0x2E: "Delete", 0x24: "Home", 0x23: "End",
    0x21: "PageUp", 0x22: "PageDown",
    0xC0: "`", 0xBD: "-", 0xBB: "=",
}
for _c in range(0x30, 0x3A):
    VK_NAMES[_c] = chr(_c)
for _c in range(0x41, 0x5B):
    VK_NAMES[_c] = chr(_c)


def vk_to_name(vk: int) -> str:
    return VK_NAMES.get(vk, f"VK_{vk:02X}")


def send_left_click() -> None:
    """Tek bir sentetik sol tık (DOWN + UP) gönderir."""
    inputs = (INPUT * 2)()
    inputs[0].type = INPUT_MOUSE
    inputs[0].mi = MOUSEINPUT(0, 0, 0, MOUSEEVENTF_LEFTDOWN, 0, 0)
    inputs[1].type = INPUT_MOUSE
    inputs[1].mi = MOUSEINPUT(0, 0, 0, MOUSEEVENTF_LEFTUP, 0, 0)
    user32.SendInput(2, inputs, ctypes.sizeof(INPUT))


def precise_sleep(duration: float, stop_event: threading.Event) -> None:
    """Yüksek hassasiyetli bekleme: uzun kısmı sleep, son 2ms spin-wait."""
    if duration <= 0:
        return
    target = time.perf_counter() + duration
    while not stop_event.is_set():
        remaining = target - time.perf_counter()
        if remaining <= 0:
            return
        if remaining > 0.004:
            time.sleep(min(remaining - 0.002, 0.015))
        elif remaining > 0.001:
            time.sleep(0.0005)
        else:
            # Çok kısa hassas döngü
            while time.perf_counter() < target:
                pass
            return


# ---------------------------------------------------------------------------
# Makro Motoru
# ---------------------------------------------------------------------------
class MacroEngine:
    def __init__(self, on_toggle_callback=None, on_hotkey_captured=None):
        self.enabled = False
        self.cps = 15.0
        self.jitter_pct = 0.0  # 0..30 arası yüzde sapma
        self.hotkey_vk = 0x75  # Varsayılan: F6
        self.capturing_hotkey = False
        self.own_hwnd = 0

        self._on_toggle_callback = on_toggle_callback
        self._on_hotkey_captured = on_hotkey_captured

        self._physical_lmb_down = False
        self._hold_start_time = 0.0
        self._stop_event = threading.Event()
        self._hook_thread_id = 0
        self._click_timestamps: deque[float] = deque()
        self._cps_lock = threading.Lock()

        # GC tarafından toplanmaması için hook callback referansları
        self._mouse_proc = HOOKPROC(self._low_level_mouse_proc)
        self._kbd_proc = HOOKPROC(self._low_level_kbd_proc)

        self._hook_thread = threading.Thread(target=self._hook_loop, daemon=True)
        self._click_thread = threading.Thread(target=self._click_loop, daemon=True)

    def start(self) -> None:
        self._hook_thread.start()
        self._click_thread.start()

    def stop(self) -> None:
        self.enabled = False
        self._physical_lmb_down = False
        self._stop_event.set()
        if self._hook_thread_id:
            user32.PostThreadMessageW(self._hook_thread_id, WM_QUIT, 0, 0)
        self._hook_thread.join(timeout=1.0)
        self._click_thread.join(timeout=1.0)

    def is_clicking_now(self) -> bool:
        return self.enabled and self._physical_lmb_down and not self._is_cursor_on_own_window()

    def get_measured_cps(self) -> int:
        now = time.perf_counter()
        with self._cps_lock:
            while self._click_timestamps and (now - self._click_timestamps[0]) > 1.0:
                self._click_timestamps.popleft()
            return len(self._click_timestamps)

    def _record_click(self) -> None:
        now = time.perf_counter()
        with self._cps_lock:
            self._click_timestamps.append(now)

    def _is_cursor_on_own_window(self) -> bool:
        if not self.own_hwnd:
            return False
        pt = POINT()
        if user32.GetCursorPos(ctypes.byref(pt)):
            hwnd = user32.WindowFromPoint(pt)
            if hwnd:
                root = user32.GetAncestor(hwnd, GA_ROOT)
                if root == self.own_hwnd or hwnd == self.own_hwnd:
                    return True
        return False

    def _low_level_mouse_proc(self, nCode, wParam, lParam):
        if nCode >= 0:
            info = ctypes.cast(lParam, ctypes.POINTER(MSLLHOOKSTRUCT)).contents
            is_injected = bool(info.flags & (LLMHF_INJECTED | LLMHF_LOWER_IL_INJECTED))

            if wParam == WM_LBUTTONDOWN:
                self._record_click()
                if not is_injected:
                    self._physical_lmb_down = True
                    self._hold_start_time = time.perf_counter()
            elif wParam == WM_LBUTTONUP:
                if not is_injected:
                    self._physical_lmb_down = False

        return user32.CallNextHookEx(None, nCode, wParam, lParam)

    def _low_level_kbd_proc(self, nCode, wParam, lParam):
        if nCode >= 0 and wParam in (WM_KEYDOWN, WM_SYSKEYDOWN):
            info = ctypes.cast(lParam, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
            vk = int(info.vkCode)

            if self.capturing_hotkey:
                # ESC ile iptal
                self.capturing_hotkey = False
                if vk != 0x1B:
                    self.hotkey_vk = vk
                if self._on_hotkey_captured:
                    self._on_hotkey_captured(self.hotkey_vk)
            elif vk == self.hotkey_vk:
                self.enabled = not self.enabled
                if not self.enabled:
                    self._physical_lmb_down = False
                if self._on_toggle_callback:
                    self._on_toggle_callback(self.enabled)

        return user32.CallNextHookEx(None, nCode, wParam, lParam)

    def _hook_loop(self) -> None:
        self._hook_thread_id = kernel32.GetCurrentThreadId()
        mouse_hook = user32.SetWindowsHookExW(WH_MOUSE_LL, self._mouse_proc, None, 0)
        kbd_hook = user32.SetWindowsHookExW(WH_KEYBOARD_LL, self._kbd_proc, None, 0)

        msg = wintypes.MSG()
        while not self._stop_event.is_set():
            res = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
            if res <= 0:
                break

        if mouse_hook:
            user32.UnhookWindowsHookEx(mouse_hook)
        if kbd_hook:
            user32.UnhookWindowsHookEx(kbd_hook)

    def _click_loop(self) -> None:
        while not self._stop_event.is_set():
            if self.enabled and self._physical_lmb_down and not self._is_cursor_on_own_window():
                cps = max(1.0, min(100.0, float(self.cps)))
                base_interval = 1.0 / cps

                # Normal tek tıklamaların bozulmaması için ilk periyot beklemesi
                elapsed = time.perf_counter() - self._hold_start_time
                initial_delay = max(0.035, base_interval)
                if elapsed < initial_delay:
                    precise_sleep(initial_delay - elapsed, self._stop_event)
                    if not (self.enabled and self._physical_lmb_down and not self._is_cursor_on_own_window()):
                        continue

                if self.jitter_pct > 0:
                    spread = base_interval * (self.jitter_pct / 100.0)
                    interval = max(0.005, base_interval + random.uniform(-spread, spread))
                else:
                    interval = base_interval

                send_left_click()
                precise_sleep(interval, self._stop_event)
            else:
                time.sleep(0.005)


# ---------------------------------------------------------------------------
# Ayar Yönetimi (%APPDATA%\CPSMacro\config.json)
# ---------------------------------------------------------------------------
_APPDATA = os.environ.get("APPDATA") or os.path.expanduser("~")
CONFIG_DIR = os.path.join(_APPDATA, "CPSMacro")
CONFIG_PATH = os.path.join(CONFIG_DIR, "config.json")

DEFAULT_CONFIG = {
    "cps": 16,
    "jitter": 8,
    "hotkey_vk": 0x75,  # F6
    "always_on_top": True,
}


def load_config() -> dict:
    cfg = dict(DEFAULT_CONFIG)
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                cfg.update(data)
        except Exception:
            pass
    return cfg


def save_config(cfg: dict) -> None:
    try:
        os.makedirs(CONFIG_DIR, exist_ok=True)
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Kullanıcı Arayüzü (Sade, Karanlık, Keskin Hatlı)
# ---------------------------------------------------------------------------
BG = "#121418"
SURFACE = "#1A1D24"
BORDER = "#2A2F3A"
TEXT = "#ECEFF4"
MUTED = "#8B93A3"
ACCENT = "#3B82F6"
ACCENT_HOVER = "#2563EB"
GREEN = "#22C55E"
AMBER = "#F59E0B"
RED = "#EF4444"


def _resource_path(filename: str) -> str:
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, filename)


class MacroApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.cfg = load_config()

        self.root.title("CPS Macro")
        self.root.resizable(False, False)
        self.root.configure(bg=BG)
        try:
            ico_path = _resource_path("icon.ico")
            if os.path.exists(ico_path):
                self.root.iconbitmap(default=ico_path)
        except Exception:
            pass

        self.engine = MacroEngine(
            on_toggle_callback=self._on_engine_toggle,
            on_hotkey_captured=self._on_hotkey_captured,
        )
        self.engine.cps = float(self.cfg["cps"])
        self.engine.jitter_pct = float(self.cfg["jitter"])
        self.engine.hotkey_vk = int(self.cfg["hotkey_vk"])

        self.cps_var = tk.IntVar(value=int(self.cfg["cps"]))
        self.jitter_var = tk.IntVar(value=int(self.cfg["jitter"]))
        self.topmost_var = tk.BooleanVar(value=bool(self.cfg["always_on_top"]))

        self._setup_styles()
        self._build_ui()

        self.root.attributes("-topmost", self.topmost_var.get())
        self.root.update_idletasks()
        self.engine.own_hwnd = self._get_root_hwnd()
        self.engine.start()

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self._poll_ui()

    def _get_root_hwnd(self) -> int:
        try:
            return user32.GetAncestor(self.root.winfo_id(), GA_ROOT)
        except Exception:
            return 0

    def _setup_styles(self) -> None:
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            "Dark.Horizontal.TScale",
            background=SURFACE,
            troughcolor="#0E1014",
            bordercolor=BORDER,
            lightcolor=ACCENT,
            darkcolor=ACCENT,
            sliderthickness=14,
            sliderlength=16,
        )

    def _build_ui(self) -> None:
        pad = tk.Frame(self.root, bg=BG)
        pad.pack(fill="both", expand=True, padx=16, pady=14)

        # Üst Başlık ve Durum Rozeti
        header = tk.Frame(pad, bg=BG)
        header.pack(fill="x", pady=(0, 12))

        tk.Label(
            header,
            text="CPS MACRO",
            font=("Segoe UI", 13, "bold"),
            fg=TEXT,
            bg=BG,
        ).pack(side="left")

        self.status_badge = tk.Label(
            header,
            text="KAPALI",
            font=("Segoe UI", 9, "bold"),
            fg=MUTED,
            bg=SURFACE,
            padx=10,
            pady=3,
            highlightthickness=1,
            highlightbackground=BORDER,
        )
        self.status_badge.pack(side="right")

        # Canlı CPS Kartı
        live_card = tk.Frame(
            pad, bg=SURFACE, highlightthickness=1, highlightbackground=BORDER
        )
        live_card.pack(fill="x", pady=(0, 10))

        live_inner = tk.Frame(live_card, bg=SURFACE)
        live_inner.pack(fill="x", padx=14, pady=10)

        left_col = tk.Frame(live_inner, bg=SURFACE)
        left_col.pack(side="left")

        tk.Label(
            left_col,
            text="ANLIK CPS",
            font=("Segoe UI", 8, "bold"),
            fg=MUTED,
            bg=SURFACE,
        ).pack(anchor="w")

        self.live_cps_label = tk.Label(
            left_col,
            text="0",
            font=("Consolas", 26, "bold"),
            fg=TEXT,
            bg=SURFACE,
        )
        self.live_cps_label.pack(anchor="w")

        right_col = tk.Frame(live_inner, bg=SURFACE)
        right_col.pack(side="right", anchor="e")

        self.toggle_btn = tk.Button(
            right_col,
            text="BAŞLAT",
            font=("Segoe UI", 10, "bold"),
            fg="#FFFFFF",
            bg=ACCENT,
            activebackground=ACCENT_HOVER,
            activeforeground="#FFFFFF",
            relief="flat",
            cursor="hand2",
            width=12,
            pady=7,
            command=self._toggle_macro,
        )
        self.toggle_btn.pack(anchor="e")

        tk.Label(
            right_col,
            text="Sol tıka basılı tutunca çalışır",
            font=("Segoe UI", 8),
            fg=MUTED,
            bg=SURFACE,
        ).pack(anchor="e", pady=(4, 0))

        # CPS Ayar Kartı
        cps_card = tk.Frame(
            pad, bg=SURFACE, highlightthickness=1, highlightbackground=BORDER
        )
        cps_card.pack(fill="x", pady=(0, 10))

        cps_inner = tk.Frame(cps_card, bg=SURFACE)
        cps_inner.pack(fill="x", padx=14, pady=12)

        cps_top = tk.Frame(cps_inner, bg=SURFACE)
        cps_top.pack(fill="x")

        tk.Label(
            cps_top,
            text="Hedef CPS",
            font=("Segoe UI", 10, "bold"),
            fg=TEXT,
            bg=SURFACE,
        ).pack(side="left")

        self.cps_entry = tk.Entry(
            cps_top,
            textvariable=self.cps_var,
            font=("Consolas", 11, "bold"),
            fg=TEXT,
            bg="#0E1014",
            insertbackground=TEXT,
            relief="flat",
            width=5,
            justify="center",
            highlightthickness=1,
            highlightbackground=BORDER,
        )
        self.cps_entry.pack(side="right")
        self.cps_entry.bind("<Return>", self._on_cps_entry_commit)
        self.cps_entry.bind("<FocusOut>", self._on_cps_entry_commit)

        self.cps_scale = ttk.Scale(
            cps_inner,
            from_=1,
            to=60,
            orient="horizontal",
            style="Dark.Horizontal.TScale",
            command=self._on_cps_slider,
        )
        self.cps_scale.set(self.cps_var.get())
        self.cps_scale.pack(fill="x", pady=(8, 6))

        # Hızlı CPS Presetleri
        presets = tk.Frame(cps_inner, bg=SURFACE)
        presets.pack(fill="x")
        for val in (10, 15, 20, 30, 50):
            tk.Button(
                presets,
                text=f"{val}",
                font=("Consolas", 9),
                fg=TEXT,
                bg="#232833",
                activebackground=ACCENT,
                activeforeground="#FFFFFF",
                relief="flat",
                cursor="hand2",
                width=5,
                pady=2,
                command=lambda v=val: self._set_cps(v),
            ).pack(side="left", padx=(0, 6))

        # Jitter (Doğal Sapma) Ayarı
        jitter_card = tk.Frame(
            pad, bg=SURFACE, highlightthickness=1, highlightbackground=BORDER
        )
        jitter_card.pack(fill="x", pady=(0, 10))

        jitter_inner = tk.Frame(jitter_card, bg=SURFACE)
        jitter_inner.pack(fill="x", padx=14, pady=10)

        j_top = tk.Frame(jitter_inner, bg=SURFACE)
        j_top.pack(fill="x")

        tk.Label(
            j_top,
            text="Rastgele Sapma (Jitter)",
            font=("Segoe UI", 9, "bold"),
            fg=TEXT,
            bg=SURFACE,
        ).pack(side="left")

        self.jitter_label = tk.Label(
            j_top,
            text=f"±%{self.jitter_var.get()}",
            font=("Consolas", 10, "bold"),
            fg=MUTED,
            bg=SURFACE,
        )
        self.jitter_label.pack(side="right")

        self.jitter_scale = ttk.Scale(
            jitter_inner,
            from_=0,
            to=30,
            orient="horizontal",
            style="Dark.Horizontal.TScale",
            command=self._on_jitter_slider,
        )
        self.jitter_scale.set(self.jitter_var.get())
        self.jitter_scale.pack(fill="x", pady=(6, 0))

        # Alt Kontroller: Kısayol Tuşu ve Her Zaman Üstte
        bottom_card = tk.Frame(
            pad, bg=SURFACE, highlightthickness=1, highlightbackground=BORDER
        )
        bottom_card.pack(fill="x")

        b_inner = tk.Frame(bottom_card, bg=SURFACE)
        b_inner.pack(fill="x", padx=14, pady=10)

        hk_row = tk.Frame(b_inner, bg=SURFACE)
        hk_row.pack(fill="x", pady=(0, 8))

        tk.Label(
            hk_row,
            text="Aç/Kapat Kısayolu",
            font=("Segoe UI", 9),
            fg=TEXT,
            bg=SURFACE,
        ).pack(side="left")

        self.hotkey_btn = tk.Button(
            hk_row,
            text=vk_to_name(self.engine.hotkey_vk),
            font=("Consolas", 9, "bold"),
            fg=TEXT,
            bg="#232833",
            activebackground=ACCENT,
            activeforeground="#FFFFFF",
            relief="flat",
            cursor="hand2",
            width=11,
            pady=3,
            command=self._start_hotkey_capture,
        )
        self.hotkey_btn.pack(side="right")

        top_check = tk.Checkbutton(
            b_inner,
            text="Pencereyi her zaman üstte tut",
            variable=self.topmost_var,
            command=self._on_topmost_change,
            font=("Segoe UI", 9),
            fg=MUTED,
            bg=SURFACE,
            activebackground=SURFACE,
            activeforeground=TEXT,
            selectcolor="#0E1014",
            cursor="hand2",
        )
        top_check.pack(anchor="w")

    # --- Olay Yöneticileri ---
    def _set_cps(self, value: int) -> None:
        clamped = max(1, min(100, int(value)))
        self.cps_var.set(clamped)
        self.cps_scale.set(min(60, clamped))
        self.engine.cps = float(clamped)
        self._persist()

    def _on_cps_slider(self, val: str) -> None:
        iv = max(1, min(60, int(round(float(val)))))
        if self.cps_var.get() != iv:
            self.cps_var.set(iv)
        self.engine.cps = float(iv)
        self._persist()

    def _on_cps_entry_commit(self, _event=None) -> None:
        try:
            raw = int(self.cps_entry.get().strip())
        except ValueError:
            raw = int(self.engine.cps)
        self._set_cps(raw)

    def _on_jitter_slider(self, val: str) -> None:
        iv = max(0, min(30, int(round(float(val)))))
        self.jitter_var.set(iv)
        self.jitter_label.config(text=f"±%{iv}")
        self.engine.jitter_pct = float(iv)
        self._persist()

    def _on_topmost_change(self) -> None:
        self.root.attributes("-topmost", self.topmost_var.get())
        self._persist()

    def _toggle_macro(self) -> None:
        self.engine.enabled = not self.engine.enabled
        self._refresh_toggle_ui()

    def _on_engine_toggle(self, _enabled: bool) -> None:
        self.root.after(0, self._refresh_toggle_ui)

    def _start_hotkey_capture(self) -> None:
        self.engine.capturing_hotkey = True
        self.hotkey_btn.config(text="Tuşa bas...", bg=AMBER, fg="#111111")

    def _on_hotkey_captured(self, vk: int) -> None:
        def _update():
            self.hotkey_btn.config(text=vk_to_name(vk), bg="#232833", fg=TEXT)
            self._persist()
        self.root.after(0, _update)

    def _refresh_toggle_ui(self) -> None:
        if self.engine.enabled:
            self.toggle_btn.config(text="DURDUR", bg=RED, activebackground="#DC2626")
        else:
            self.toggle_btn.config(text="BAŞLAT", bg=ACCENT, activebackground=ACCENT_HOVER)

    def _poll_ui(self) -> None:
        cps = self.engine.get_measured_cps()
        self.live_cps_label.config(text=str(cps))

        if not self.engine.enabled:
            self.status_badge.config(text="KAPALI", fg=MUTED, highlightbackground=BORDER)
        elif self.engine.is_clicking_now():
            self.status_badge.config(text="TIKLIYOR", fg=GREEN, highlightbackground=GREEN)
        else:
            self.status_badge.config(text="HAZIR", fg=AMBER, highlightbackground=AMBER)

        self.root.after(60, self._poll_ui)

    def _persist(self) -> None:
        save_config({
            "cps": int(self.engine.cps),
            "jitter": int(self.engine.jitter_pct),
            "hotkey_vk": int(self.engine.hotkey_vk),
            "always_on_top": bool(self.topmost_var.get()),
        })

    def _on_close(self) -> None:
        self._persist()
        self.engine.stop()
        self.root.destroy()


def main() -> None:
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    root = tk.Tk()
    MacroApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
