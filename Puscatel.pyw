# -*- coding: utf-8 -*-
"""Пускатель .py/.pyw/.exe. Только Windows, Python 3.8+, без зависимостей."""
import os, sys, json, time, queue, threading, subprocess, ctypes
from ctypes import wintypes as W
import tkinter as tk
from tkinter import ttk, filedialog, simpledialog, font as tkfont

BASE = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
DB = os.path.join(BASE, "Puscatel.json")
CACHE = os.path.join(BASE, "Puscatel_cache.json")
EXT = (".py", ".pyw", ".exe")
SKIP = ["venv", ".venv", "env", "__pycache__", "site-packages", "node_modules",
        ".git", "windows", "appdata", "$recycle.bin"]
PAPER, PANEL, INK, MUTED, SEL = "#f3ead7", "#e9dec4", "#3d3427", "#9a8c72", "#e2d1a8"

u32, sh = ctypes.WinDLL("user32"), ctypes.WinDLL("shell32")
WPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, W.HWND, W.UINT, W.WPARAM, W.LPARAM)
SetProc = getattr(u32, "SetWindowLongPtrW", None) or u32.SetWindowLongW
SetProc.argtypes = [W.HWND, ctypes.c_int, ctypes.c_void_p]
SetProc.restype = ctypes.c_void_p
u32.CallWindowProcW.argtypes = [ctypes.c_void_p, W.HWND, W.UINT, W.WPARAM, W.LPARAM]
u32.CallWindowProcW.restype = ctypes.c_ssize_t
u32.GetParent.argtypes, u32.GetParent.restype = [W.HWND], W.HWND
u32.ClientToScreen.argtypes = [W.HWND, ctypes.POINTER(W.POINT)]
sh.DragAcceptFiles.argtypes = [W.HWND, W.BOOL]
sh.DragQueryFileW.argtypes = [W.HANDLE, W.UINT, W.LPWSTR, W.UINT]
sh.DragQueryPoint.argtypes = [W.HANDLE, ctypes.POINTER(W.POINT)]
sh.DragFinish.argtypes = [W.HANDLE]
sh.ShellExecuteW.argtypes = [W.HWND, W.LPCWSTR, W.LPCWSTR, W.LPCWSTR, W.LPCWSTR, ctypes.c_int]
sh.ShellExecuteW.restype = ctypes.c_void_p
sh.ILCreateFromPathW.argtypes, sh.ILCreateFromPathW.restype = [W.LPCWSTR], ctypes.c_void_p
sh.ILFree.argtypes = [ctypes.c_void_p]
sh.SHOpenFolderAndSelectItems.argtypes = [ctypes.c_void_p, W.UINT, ctypes.c_void_p, W.DWORD]

import Puscatel_search as ps
import winreg

def is_prog(p):
    return p.lower().endswith(EXT)

class NOTIFYICONDATAW(ctypes.Structure):
    _fields_ = [
        ("cbSize", W.DWORD), ("hWnd", W.HWND), ("uID", W.UINT),
        ("uFlags", W.UINT), ("uCallbackMessage", W.UINT), ("hIcon", W.HICON),
        ("szTip", W.WCHAR * 128), ("dwState", W.DWORD), ("dwStateMask", W.DWORD),
        ("szInfo", W.WCHAR * 256), ("uVersion", W.UINT), ("szInfoTitle", W.WCHAR * 64),
        ("dwInfoFlags", W.DWORD), ("guidItem", ctypes.c_byte * 16), ("hBalloonIcon", W.HICON),
    ]

u32.RegisterHotKey.argtypes = [W.HWND, ctypes.c_int, W.UINT, W.UINT]
u32.RegisterHotKey.restype = W.BOOL
u32.UnregisterHotKey.argtypes = [W.HWND, ctypes.c_int]
u32.RegisterWindowMessageW.argtypes = [W.LPCWSTR]
u32.RegisterWindowMessageW.restype = W.UINT
u32.SetForegroundWindow.argtypes = [W.HWND]
u32.LoadIconW.argtypes = [W.HINSTANCE, ctypes.c_void_p]
u32.LoadIconW.restype = W.HICON
u32.DestroyIcon.argtypes = [W.HICON]
u32.LoadImageW.argtypes = [W.HINSTANCE, W.LPCWSTR, W.UINT, ctypes.c_int, ctypes.c_int, W.UINT]
u32.LoadImageW.restype = W.HANDLE
sh.Shell_NotifyIconW.argtypes = [W.DWORD, ctypes.POINTER(NOTIFYICONDATAW)]


class App:
    def __init__(self):
        try: ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception: pass
        self.d = {"roots": [], "cache": {}, "favs": [], "stats": {},
                  "skip": SKIP, "size": 10, "geometry": "1100x640"}
        try:
            with open(DB, encoding="utf-8") as f: self.d.update(json.load(f))
        except FileNotFoundError: pass
        except Exception:
            try: os.replace(DB, DB + ".bad")   # не затираем повреждённую базу
            except OSError: pass
        self.d.pop("prof", None)
        try:
            with open(CACHE, encoding="utf-8") as f: self.d["cache"] = json.load(f)
        except (OSError, ValueError): pass
        self.q, self.drops = queue.Queue(), queue.Queue()
        self.gen, self.drag = 0, None
        self.tip, self.tip_job = None, None
        self.folder = ""
        self.last_file = self.d.get("last_file", "")
        self.sort_col = self.d.get("sort_col", "runs")
        self.sort_rev = self.d.get("sort_rev", True)
        self.tmap, self.fmap, self.rows = {}, {}, {}
        self.last_click = (None, None, 0.0)
        self.ui()
        self.hook()
        self.fill_tree(); self.fill_favs()
        self.scan()
        self.poll()



    # ---------- интерфейс ----------
    def ui(self):
            r = self.root = tk.Tk()
            r.title("Пускатель"); r.geometry(self.d["geometry"]); r.configure(bg=PAPER)
            if os.path.isfile(os.path.join(BASE, "Puscatel.ico")):
                r.iconbitmap(os.path.join(BASE, "Puscatel.ico"))
            self.style = ttk.Style(r); self.style.theme_use("clam")
            self.style.configure(".", background=PAPER, foreground=INK, fieldbackground=PAPER)
            self.style.map("Treeview", background=[("selected", SEL)], foreground=[("selected", INK)])

            top = ttk.Frame(r); top.pack(fill="x", padx=8, pady=6)
            for text, cmd in (("+ Папка", self.add_root), ("+ Группа", self.add_group),
                              ("⟳", lambda: self.scan(True)), ("Исключения", self.edit_skip),
                              ("↑ Все", self.show_all), ("★", lambda: self.sort_by("fav"))):
                ttk.Button(top, text=text, command=cmd).pack(side="left", padx=(0, 4))
            ttk.Label(top, text="Поиск:").pack(side="left", padx=(10, 4))
            self.find = tk.StringVar()
            self.entry = ttk.Entry(top, textvariable=self.find)
            self.entry.pack(side="left", fill="x", expand=True)
            self.find.trace_add("write", lambda *a: self.fill_list())
            ttk.Button(top, text="?", width=3, command=self.show_help).pack(side="left", padx=(6, 0))

            bot = ttk.Frame(r); bot.pack(side="bottom", fill="x", padx=8, pady=6)
            ttk.Button(bot, text="▶ Запуск", command=self.run_selected).pack(side="right")
            self.status = ttk.Label(bot, foreground=MUTED, width=1)
            self.status.pack(side="left", fill="x", expand=True)

            pan = self.pan = ttk.Panedwindow(r, orient="horizontal")
            pan.pack(fill="both", expand=True, padx=8)

            f1 = ttk.Frame(pan)
            self.fav = ttk.Treeview(f1, selectmode="browse")
            s1 = ttk.Scrollbar(f1, command=self.fav.yview); self.fav.configure(yscrollcommand=s1.set)
            s1.pack(side="right", fill="y"); self.fav.pack(fill="both", expand=True)
            self.fav.column("#0", width=220); self.fav.heading("#0", text="★ Избранное")
            pan.add(f1, weight=1)

            f2 = ttk.Frame(pan)
            self.tree = ttk.Treeview(f2, selectmode="browse")
            s2 = ttk.Scrollbar(f2, command=self.tree.yview); self.tree.configure(yscrollcommand=s2.set)
            s2.pack(side="right", fill="y"); self.tree.pack(fill="both", expand=True)
            self.tree.column("#0", width=240); self.tree.heading("#0", text="Каталоги")
            pan.add(f2, weight=1)

            f3 = ttk.Frame(pan)
            self.list = ttk.Treeview(f3, selectmode="extended", columns=("path", "runs", "type", "date"))
            s3 = ttk.Scrollbar(f3, command=self.list.yview); self.list.configure(yscrollcommand=s3.set)
            s3.pack(side="right", fill="y"); self.list.pack(fill="both", expand=True)
            cols = (("#0", "Файл", 220, "w", False), ("path", "Путь", 230, "w", True),
                    ("runs", "Зап.", 50, "center", False), ("type", "Тип", 50, "center", False),
                    ("date", "Изменён", 85, "center", False))
            for col, text, width, anc, st_flag in cols:
                self.list.heading(col, text=text, command=lambda c=col: self.sort_by(c))
                self.list.column(col, width=width, anchor=anc, stretch=st_flag, minwidth=35)
            pan.add(f3, weight=2)

            self.fav.tag_configure("missing", foreground=MUTED)
            self.apply_font()

            self.tree.bind("<<TreeviewSelect>>", self.pick_folder)
            self.tree.bind("<Button-3>", self.tree_menu)
            self.tree.bind("<ButtonPress-1>", self.press)
            self.tree.bind("<B1-Motion>", self.motion)
            self.tree.bind("<ButtonRelease-1>", self.release)
            for t in (self.fav, self.list):
                t.bind("<Double-1>", self.double)
                t.bind("<Button-3>", self.file_menu)
                t.bind("<ButtonPress-1>", self.press)
                t.bind("<B1-Motion>", self.motion)
                t.bind("<ButtonRelease-1>", self.release)
                t.bind("<<TreeviewSelect>>", self.show_path)
            self.list.bind("<Motion>", self.hover_path)
            self.list.bind("<Leave>", lambda e: self.hover_path(None))
            self.fav.bind("<Delete>", lambda e: self.unfav())
            r.bind_all("<Key>", self.key)
            r.bind_all("<Alt-MouseWheel>", self.zoom)
            r.protocol("WM_DELETE_WINDOW", self.close)

    def apply_font(self):
        fnt = tkfont.Font(family="Segoe UI", size=self.d["size"])
        self.style.configure("Treeview", font=("Segoe UI", self.d["size"]),
                             background=PAPER, rowheight=fnt.metrics("linespace") + 6)
        self.style.configure("Treeview.Heading", background=PANEL)

    def zoom(self, e):
        self.d["size"] = max(8, min(22, self.d["size"] + (1 if e.delta > 0 else -1)))
        self.apply_font()
        return "break"

    # ---------- перетаскивание из Проводника ----------
    def hook(self):
            self.root.update_idletasks()
            self.hwnd = u32.GetParent(self.root.winfo_id())
            self.proc = WPROC(self.wndproc)
            self.old = SetProc(self.hwnd, -4, ctypes.cast(self.proc, ctypes.c_void_p))
            sh.DragAcceptFiles(self.hwnd, True)
            self.hk_ok = bool(u32.RegisterHotKey(self.hwnd, 1, 0x0002, 0xC0))   # Ctrl + ~
            self.tb_msg = u32.RegisterWindowMessageW("TaskbarCreated")
            self.nid = NOTIFYICONDATAW()
            self.nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
            self.nid.hWnd = self.hwnd
            self.nid.uID = 1
            self.nid.uFlags = 0x0007                         # MESSAGE | ICON | TIP
            self.nid.uCallbackMessage = 0x8001

            # Берём иконку из _MEIPASS (от твоего сборщика) или рядом со скриптом
            meipass = getattr(sys, "_MEIPASS", BASE)
            ico = next((p for p in (
                os.path.join(meipass, "_embedded_app_icon.ico"),
                os.path.join(BASE, "Puscatel.ico"),
            ) if os.path.isfile(p)), None)
            hico = u32.LoadImageW(None, ico, 1, 16, 16, 0x0010) if ico else None

            self.nid.hIcon = hico or u32.LoadIconW(None, ctypes.c_void_p(32512))
            self.nid.szTip = "Пускатель (Ctrl+~)" if self.hk_ok else "Пускатель (Ctrl+~ занята)"
            sh.Shell_NotifyIconW(0, ctypes.byref(self.nid))  # NIM_ADD
            if not self.hk_ok:
                self.status["text"] = "Внимание: горячая клавиша Ctrl+~ занята другой программой"
            self._sashes_done = False
            if "--show" not in sys.argv[1:]:
                self.root.attributes("-alpha", 0.0)
                self.root.after(10, self.root.withdraw)
            else:
                self._apply_sashes()


    def wndproc(self, hwnd, msg, wp, lp):
        if msg == getattr(self, "tb_msg", None):
            sh.Shell_NotifyIconW(0, ctypes.byref(self.nid))
            return 0
        if msg == globals().get("WAKE_MSG"):
            self.drops.put(("show", None, None))
            return 0
        if msg == 0x0011:                      # WM_QUERYENDSESSION (выключение/перезагрузка Windows)
            self.save()
            return 1
        if msg == 0x0312 and wp == 1:          # WM_HOTKEY (Ctrl + ~)
            self.drops.put(("toggle", None, None))
            return 0
        if msg == 0x8001:                      # клик по иконке в трее
            if lp in (0x0202, 0x0203):         # ЛКМ отпущена или двойной клик
                self.drops.put(("toggle", None, None))
            elif lp == 0x0205:                 # ПКМ по иконке в трее
                self.drops.put(("tray_menu", None, None))
            return 0
        if msg == 0x0233:                      # WM_DROPFILES, здесь Tk не трогаем
            paths = []
            for i in range(sh.DragQueryFileW(wp, 0xFFFFFFFF, None, 0)):
                buf = ctypes.create_unicode_buffer(32768)
                sh.DragQueryFileW(wp, i, buf, len(buf))
                paths.append(buf.value)
            pt = W.POINT()
            sh.DragQueryPoint(wp, ctypes.byref(pt))
            u32.ClientToScreen(hwnd, ctypes.byref(pt))
            sh.DragFinish(wp)
            self.drops.put((paths, pt.x, pt.y))
            return 0
        return u32.CallWindowProcW(self.old, hwnd, msg, wp, lp)

    def dropped(self, paths, x, y):
        target = self.root.winfo_containing(x, y)
        added = False
        for p in paths:
            if os.path.isdir(p) and target is not self.fav:
                added |= self.add_path(p)
            elif is_prog(p) or os.path.isdir(p):
                self.put_fav(p, self.fav.identify_row(y - self.fav.winfo_rooty())
                             if target is self.fav else "")
        if added: self.scan()

    # ---------- сканирование ----------
    def add_path(self, p):
        p = os.path.normpath(p)
        if p in self.d["roots"]: return False
        self.d["roots"].append(p)
        self.fill_tree(); self.save()
        return True

    def add_root(self):
        p = filedialog.askdirectory()
        if p and self.add_path(p): self.scan()

    def scan(self, force=False):
        self.gen += 1
        self.status["text"] = "Сканирование…"
        known = {}
        if not force:
            for items in self.d["cache"].values():
                for item in items:
                    if len(item) > 2:
                        known[item[0]] = (item[1], item[2])
        args = (self.gen, list(self.d["roots"]), {s.lower() for s in self.d["skip"]}, known)
        threading.Thread(target=self.worker, args=args, daemon=True).start()

    def worker(self, gen, roots, skip, known):
        for root in roots:
            if not os.path.isdir(root): continue   # диск отключён: оставляем кэш
            found = []
            for d, dirs, files in os.walk(root):
                if gen != self.gen: return
                dirs[:] = [n for n in dirs if n.lower() not in skip
                           and os.path.join(d, n).lower() not in skip]
                for n in files:
                    if is_prog(n):
                        nl = n.lower()
                        p = os.path.join(d, n)
                        if nl in skip or p.lower() in skip: continue
                        try:
                            st = os.stat(p)
                            mtime = max(st.st_mtime, st.st_ctime)
                            cached = known.get(p)
                            if cached and cached[0] == mtime:
                                desc = cached[1]
                            else:
                                desc = ps.exe_info(p)
                            found.append([p, mtime, desc])
                        except OSError: pass
                self.q.put((gen, "progress", d))
            self.q.put((gen, root, found))
        self.q.put((gen, "done", None))

    def _autostart_cmd(self):
        if getattr(sys, "frozen", False):
            return '"%s" --tray' % os.path.abspath(sys.executable)
        pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
        exe = pyw if os.path.isfile(pyw) else sys.executable
        return '"%s" "%s" --tray' % (exe, os.path.abspath(__file__))

    def is_autostart(self):
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r"Software\Microsoft\Windows\CurrentVersion\Run",
                                0, winreg.KEY_READ) as k:
                val, _ = winreg.QueryValueEx(k, "Puscatel")
                return bool(val)
        except OSError:
            return False

    def toggle_autostart(self):
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r"Software\Microsoft\Windows\CurrentVersion\Run",
                                0, winreg.KEY_SET_VALUE) as k:
                if self.is_autostart():
                    winreg.DeleteValue(k, "Puscatel")
                    self.status["text"] = "Автозагрузка с Windows отключена"
                else:
                    winreg.SetValueEx(k, "Puscatel", 0, winreg.REG_SZ, self._autostart_cmd())
                    self.status["text"] = "Автозагрузка с Windows включена"
        except OSError as ex:
            self.status["text"] = "Ошибка реестра: %s" % ex

    def poll(self):
        while not self.drops.empty():
            first, x, y = self.drops.get()
            if first == "toggle":
                self.toggle_win()
            elif first == "show":
                if self.root.state() == "withdrawn":
                    self.toggle_win()
                else:
                    self.root.lift()
                    u32.SetForegroundWindow(self.hwnd)
                    self.entry.focus_set()
            elif first == "tray_menu":
                m = tk.Menu(self.root, tearoff=0, bg=PAPER, fg=INK)
                lbl = "Открыть / Свернуть (Ctrl+~)" if getattr(self, "hk_ok", True) else "Открыть / Свернуть (Ctrl+~ занята)"
                m.add_command(label=lbl, command=self.toggle_win)
                auto_lbl = ("✓ " if self.is_autostart() else "    ") + "Запускать с Windows"
                m.add_command(label=auto_lbl, command=self.toggle_autostart)
                m.add_separator()
                m.add_command(label="Выход", command=self.quit_app)
                px, py = self.root.winfo_pointerxy()
                u32.SetForegroundWindow(self.hwnd)
                m.tk_popup(px, py)
            else:
                self.dropped(first, x, y)
        progress = None
        for _ in range(500):
            if self.q.empty(): break
            gen, what, data = self.q.get()
            if gen != self.gen: continue
            if what == "progress": progress = data
            elif what == "done":
                progress = None
                self.fill_tree(); self.save(); self.save_cache()
                msg = "Готово: %d файлов" % len(self.all_files())
                if not getattr(self, "hk_ok", True):
                    msg += "  |  Ctrl+~ занята другой программой"
                self.status["text"] = msg
            else:
                self.d["cache"][what] = data
                self.fill_tree()
        if progress: self.status["text"] = "Сканирование: " + progress
        self.root.after(100, self.poll)

    def all_files(self):
            res = {}
            for r in self.d["roots"]:
                for item in self.d["cache"].get(r, []):
                    res[item[0]] = (item[1], item[2] if len(item) > 2 else "")
            return res

    # ---------- дерево и список ----------
    def fill_tree(self):
            if self.tmap:
                opened = {p for i, p in self.tmap.items() if self.tree.item(i, "open")}
                self.d["opened"] = list(opened)
            else:
                opened = set(self.d.get("opened", self.d["roots"]))
            self.tree.delete(*self.tree.get_children()); self.tmap = {}
            select = None
            for root in self.d["roots"]:
                top = self.tree.insert("", "end", text=root, open=root in opened)
                self.tmap[top] = root
                nodes = {root: top}
                dirs = {os.path.dirname(item[0]) for item in self.d["cache"].get(root, [])}
                for d in sorted(dirs, key=str.lower):
                    rel = os.path.relpath(d, root)
                    cur = root
                    for part in ([] if rel == "." else rel.split(os.sep)):
                        nxt = os.path.join(cur, part)
                        if nxt not in nodes:
                            nodes[nxt] = self.tree.insert(nodes[cur], "end", text=part, open=nxt in opened)
                            self.tmap[nodes[nxt]] = nxt
                        cur = nxt
                select = nodes.get(self.folder, select)
            if select:
                self.tree.selection_set(select)
                self.tree.see(select)
            self.fill_list()

    def pick_folder(self, _):
        s = self.tree.selection()
        if s and self.tmap[s[0]] != self.folder:
            self.folder = self.tmap[s[0]]
            if self.find.get():
                self.find.set("")
            else:
                self.fill_list()

    
    def show_all(self):
        self.folder = ""
        if self.tree.selection():
            self.tree.selection_remove(self.tree.selection())
        self.find.set("")
        self.fill_list()
        self.list.focus_set()

    def show_help(self):
            w = tk.Toplevel(self.root)
            w.title("Справка — Пускатель")
            w.configure(bg=PAPER)
            w.transient(self.root)
            txt = (
                "МЫШЬ, ПЕРЕТАСКИВАНИЕ И СОРТИРОВКА\n"
                "• Двойной клик по файлу — запустить или открыть папку (счётчик «Зап.» обновится на месте)\n"
                "• Двойной клик по колонке «Путь» — открыть папку файла в Проводнике и свернуть окно\n"
                "• Медленный повторный клик по файлу — переименовать реальный файл на диске\n"
                "• Shift / Ctrl + клик — выделить несколько файлов для массовых действий\n"
                "• Клик по шапке колонки («Файл», «Путь», «Зап.», «Тип», «Изменён») — сортировка списка\n"
                "• Кнопка ★ сверху — поднять наверх все избранные файлы\n"
                "• Перетаскивание в «Избранное» — закрепить файл, папку или поменять порядок\n"
                "• Перетаскивание корней в «Каталогах» — поменять папки местами\n"
                "• Перетаскивание из Проводника — добавить папку или файл в пускатель\n"
                "• Ширина панелей, открытые ветки и последний файл запоминаются при выходе\n\n"
                "КЛАВИШИ И РАБОТА СО СПИСКАМИ\n"
                "• Начните печатать — мгновенный поиск по именам и путям (или * / Пробел для всех)\n"
                "• ↑ Все или Esc — сбросить фильтр папки и показать общий плоский список\n"
                "• Ctrl + A / Ctrl + C — выделить все файлы в списке и скопировать их пути в буфер\n"
                "• Enter — запустить выбранный или первый найденный файл\n"
                "• Ctrl + 1…9 — мгновенный запуск первых 9 пунктов из «Избранного»\n"
                "• F2 — переименовать выбранный файл на диске\n"
                "• F5 или ⟳ — пересканировать папки\n"
                "• Alt + Колесо мыши — изменить размер шрифта\n"
                "• Delete (в Избранном) — убрать пункт из избранного\n\n"
                "ВЫЖИМКА: КАК УПРАВЛЯТЬ ИСКЛЮЧЕНИЯМИ\n"
                "• Правая кнопка мыши → «Не показывать» (один файл) или «Не показывать все <имя>».\n"
                "• Выделите пачку лишних файлов через Shift → ПКМ → «Не показывать выбранные».\n"
                "• Массовая чистка через ИИ: нажмите Ctrl+A → Ctrl+C в списке, отдайте пути ИИ для\n"
                "  отсева мусора, скопируйте ответ → «Исключения» → «+ Из буфера» → «Применить».\n"
                "• В окне «Исключения» файлы и папки разделены: сняли галочку — элемент снова виден."
            )
            tk.Label(w, text=txt, justify="left", bg=PAPER, fg=INK,
                     font=("Segoe UI", self.d["size"]), padx=18, pady=14).pack()
            ttk.Button(w, text="Закрыть", command=w.destroy).pack(pady=(0, 12))



    def sort_by(self, col):
            if self.sort_col == col:
                self.sort_rev = not self.sort_rev
            else:
                self.sort_col = col
                self.sort_rev = col in ("fav", "runs", "date")
            self.fill_list()
            self.save()



    def fill_list(self):
            keep = self.selected(self.list) or self.last_file
            self.list.delete(*self.list.get_children()); self.rows = {}
            headers = {"#0": "Файл", "path": "Путь", "runs": "Зап.", "type": "Тип", "date": "Изменён"}
            for c, title in headers.items():
                mark = (" ▼" if self.sort_rev else " ▲") if c == self.sort_col else ""
                self.list.heading(c, text=title + mark)

            fav_set = {p for b in self.boxes() for p in b if isinstance(p, str)}
            st = self.d["stats"]
            raw = self.find.get()
            raw_text = raw.strip()
            text = raw_text.lower()
            show_all = raw == " " or raw_text == "*"
            variants = ps.expand_query(text) if (text and not show_all) else []

            items = []
            for p, (m, desc) in self.all_files().items():
                name_low = (os.path.basename(p) or p).lower()
                hay = (p + " " + desc).lower()
                score = 0
                if show_all:
                    pass
                elif text:
                    score = ps.match_score(variants, hay, name_low)
                    if not score:
                        continue
                elif self.folder and os.path.dirname(p) != self.folder:
                    continue
                v = st.get(p, 0)
                cnt = v[0] if isinstance(v, list) else v
                items.append((p, m, cnt, 1 if p in fav_set else 0, score))

            if text and not show_all:
                items.sort(key=lambda x: (x[4], x[2], x[3]), reverse=True)
            elif self.sort_col == "path":
                items.sort(key=lambda x: (os.path.dirname(x[0]).lower(), os.path.basename(x[0]).lower()), reverse=self.sort_rev)
            elif self.sort_col == "fav":
                items.sort(key=lambda x: (x[3], x[2], os.path.basename(x[0]).lower()), reverse=self.sort_rev)
            elif self.sort_col == "runs":
                items.sort(key=lambda x: (x[2], os.path.basename(x[0]).lower()), reverse=self.sort_rev)
            elif self.sort_col == "type":
                items.sort(key=lambda x: (os.path.splitext(x[0])[1].lower(), os.path.basename(x[0]).lower()), reverse=self.sort_rev)
            elif self.sort_col == "date":
                items.sort(key=lambda x: (x[1], os.path.basename(x[0]).lower()), reverse=self.sort_rev)
            else:
                items.sort(key=lambda x: os.path.basename(x[0]).lower(), reverse=self.sort_rev)

            fnt = tkfont.Font(family="Segoe UI", size=self.d["size"])
            w_map = {c: fnt.measure(self.list.heading(c, "text")) + 18 for c in headers}
            pick = None
            for p, m, cnt, is_f, _ in items[:1000]:
                name = ("★ " if is_f else "") + (os.path.basename(p) or p)
                folder = os.path.dirname(p)
                r_str = str(cnt) if cnt else ""
                t_str = os.path.splitext(p)[1][1:]
                d_str = time.strftime("%d.%m.%y", time.localtime(m))
                i = self.list.insert("", "end", text=name, values=(folder, r_str, t_str, d_str))
                self.rows[i] = p
                if p == keep: pick = i
                w_map["#0"] = max(w_map["#0"], fnt.measure(name) + 28)
                w_map["runs"] = max(w_map["runs"], fnt.measure(r_str) + 16)
                w_map["type"] = max(w_map["type"], fnt.measure(t_str) + 16)
                w_map["date"] = max(w_map["date"], fnt.measure(d_str) + 16)

            self.list.column("#0", width=min(w_map["#0"], 340))
            for c in ("runs", "type", "date"):
                self.list.column(c, width=w_map[c])

            if not pick and self.rows:
                pick = next(iter(self.rows))
            if pick:
                self.list.selection_set(pick)
                self.list.see(pick)
                self.last_file = self.rows[pick]
                self.status["text"] = self.last_file

    # ---------- избранное ----------
    def alias(self, p):
            return os.path.basename(p) or p

    def fill_favs(self):
            closed = {v[1] for i, v in self.fmap.items()
                      if v[0] != "file" and not self.fav.item(i, "open")}
            self.fav.delete(*self.fav.get_children()); self.fmap = {}
            number = [0]

            def add(parent, path, box):
                text = self.alias(path)
                if box is not None and is_prog(path) and number[0] < 9:
                    number[0] += 1
                    text = "%d  %s" % (number[0], text)
                i = self.fav.insert(parent, "end", text=text,
                                    tags=() if os.path.exists(path) else ("missing",))
                self.fmap[i] = ("file", path, box)

            for item in self.d["favs"]:
                if isinstance(item, dict):
                    g = self.fav.insert("", "end", text="▣ " + item["name"],
                                        open=item["name"] not in closed)
                    self.fmap[g] = ("group", item["name"], item)
                    for p in item["items"]: add(g, p, item["items"])
                else:
                    add("", item, self.d["favs"])

    def boxes(self):
        return [self.d["favs"]] + [g["items"] for g in self.d["favs"] if isinstance(g, dict)]

    def put_fav(self, path, row="", group=None):
        """Вставить файл или переместить группу на место строки row."""
        kind, name, box = self.fmap.get(row, (None, None, None))
        item = group or os.path.normpath(path)
        if kind == "file" and name == item or box is item: return
        for b in self.boxes():
            if item in b: b.remove(item)
        dest, pos = self.d["favs"], None
        if kind == "group":
            if group: pos = dest.index(box)
            else: dest = box["items"]
        elif kind == "file" and box is not None:
            if not group or box is self.d["favs"]:
                dest, pos = box, box.index(name)
        dest.insert(len(dest) if pos is None else pos, item)
        self.fill_favs(); self.save()

    def add_group(self):
        name = simpledialog.askstring("Группа", "Название:", parent=self.root)
        if name:
            self.d["favs"].append({"name": name, "items": []})
            self.fill_favs(); self.save()

    def unfav(self):
        s = self.fav.selection()
        if not s: return
        kind, name, box = self.fmap[s[0]]
        if kind == "file" and box is not None:
            box.remove(name)
        elif kind == "group":                   # файлы группы остаются в избранном
            self.d["favs"].remove(box); self.d["favs"].extend(box["items"])
        self.fill_favs(); self.save()

    # ---------- мышь и клавиши ----------
    def press(self, e):
            w = e.widget
            row = w.identify_row(e.y)
            self.drag = (w, row, e.x_root, e.y_root, False) if row else None
            now = time.time()
            prev_w, prev_row, prev_t = self.last_click
            self.last_click = (w, row, now)
            if row and w is prev_w and row == prev_row and 0.5 <= now - prev_t <= 2.5:
                if w in (self.list, self.fav) and self.selected(w):
                    self.last_click = (None, None, 0.0)
                    w.after(50, lambda: self.start_rename(w, row))

    def start_rename(self, w, row):
            old = self.rows.get(row) if w is self.list else (
                self.fmap.get(row, (None, None))[1] if self.fmap.get(row, (None,))[0] == "file" else None)
            if not old or not os.path.isfile(old): return
            bbox = w.bbox(row, "#0")
            if not bbox: return
            x, y, width, height = bbox
            name = os.path.basename(old)
            stem, _ = os.path.splitext(name)

            ed = tk.Entry(w, font=("Segoe UI", self.d["size"]), bg="#faf5e8", fg=INK,
                          relief="solid", bd=1, highlightthickness=1, highlightcolor="#9c5a24")
            ed.insert(0, name)
            ed.select_range(0, len(stem))
            ed.icursor(len(stem))
            ed.place(x=x, y=y, width=max(width, 180), height=height)
            ed.focus_set()

            done = [False]
            def finish(commit):
                if done[0]: return
                done[0] = True
                new_name = ed.get().strip()
                ed.destroy()
                if not commit or not new_name or new_name == name: return
                new = os.path.join(os.path.dirname(old), new_name)
                if os.path.exists(new):
                    self.status["text"] = "Файл уже существует: " + new_name; return
                try:
                    os.rename(old, new)
                except OSError as ex:
                    self.status["text"] = "Ошибка переименования: %s" % ex; return
                for b in self.boxes():
                    if old in b: b[b.index(old)] = new
                if old in self.d["stats"]:
                    self.d["stats"][new] = self.d["stats"].pop(old)
                for items in self.d["cache"].values():
                    for item in items:
                        if item[0] == old: item[0] = new
                self.fill_favs(); self.fill_list(); self.save(); self.save_cache()
                self.status["text"] = "Переименовано: " + new_name

            ed.bind("<Return>", lambda e: finish(True))
            ed.bind("<Escape>", lambda e: finish(False))
            ed.bind("<FocusOut>", lambda e: finish(False))



    def motion(self, e):
        if self.drag and abs(e.x_root - self.drag[2]) + abs(e.y_root - self.drag[3]) > 8:
            self.drag = self.drag[:4] + (True,)
            self.root.configure(cursor="hand2")

    def release(self, e):
            drag, self.drag = self.drag, None
            self.root.configure(cursor="")
            if not drag or not drag[4]: return
            src, row = drag[0], drag[1]
            over = self.root.winfo_containing(e.x_root, e.y_root)

            if src is self.tree and row in self.tmap:
                p = self.tmap[row]
                if over is self.fav:
                    target = self.fav.identify_row(e.y_root - self.fav.winfo_rooty())
                    if self.fmap.get(target, ("",))[0] != "auto":
                        self.put_fav(p, target)
                elif over is self.tree and p in self.d["roots"]:
                    t_row = self.tree.identify_row(e.y_root - self.tree.winfo_rooty())
                    t_path = self.tmap.get(t_row, "")
                    dest_root = next((r for r in self.d["roots"]
                                      if t_path == r or t_path.startswith(r + os.sep)), None)
                    if dest_root and dest_root != p:
                        pos = self.d["roots"].index(dest_root)
                        self.d["roots"].remove(p)
                        self.d["roots"].insert(pos, p)
                        self.fill_tree(); self.save()
                return

            if over is not self.fav: return
            target = self.fav.identify_row(e.y_root - self.fav.winfo_rooty())
            if self.fmap.get(target, ("",))[0] == "auto": return
            if src is self.list and row in self.rows:
                self.put_fav(self.rows[row], target)
            elif src is self.fav and row in self.fmap:
                kind, name, box = self.fmap[row]
                if kind == "file": self.put_fav(name, target)
                elif kind == "group": self.put_fav("", target, box)

    def selected(self, widget):
        s = widget.selection()
        if not s: return None
        if widget is self.list: return self.rows.get(s[0])
        v = self.fmap.get(s[0])
        return v[1] if v and v[0] == "file" else None

    def current(self):
        first = self.fav if self.root.focus_get() is self.fav else self.list
        return self.selected(first)

    def show_path(self, e):
        p = self.selected(e.widget)
        if p: self.status["text"] = p

    def hover_path(self, e):
        if self.tip_job:
            self.root.after_cancel(self.tip_job)
            self.tip_job = None
        if self.tip:
            self.tip.destroy()
            self.tip = None
        if not e or (self.drag and self.drag[4]):
            return
        on_path = (e.widget.identify_region(e.x, e.y) == "cell"
                   and e.widget.identify_column(e.x) == "#1"
                   and e.widget.identify_row(e.y))
        if not on_path:
            return
        x, y = e.x_root + 14, e.y_root + 18
        def show():
            self.tip = tk.Toplevel(self.root)
            self.tip.wm_overrideredirect(True)
            self.tip.wm_geometry("+%d+%d" % (x, y))
            tk.Label(self.tip, text="Открыть папку (2×клик)", bg=PANEL, fg=INK,
                     relief="solid", bd=1, padx=6, pady=2,
                     font=("Segoe UI", max(8, self.d["size"] - 1))).pack()
        self.tip_job = self.root.after(400, show)

    def double(self, e):
        self.hover_path(None)
        row = e.widget.identify_row(e.y)
        if not row:
            return
        e.widget.selection_set(row)
        p = self.selected(e.widget)
        if not p:
            return
        if e.widget is self.list and e.widget.identify_column(e.x) == "#1":
            pidl = sh.ILCreateFromPathW(p)
            if pidl:
                sh.SHOpenFolderAndSelectItems(pidl, 0, None, 0)
                sh.ILFree(pidl)
            else:
                subprocess.Popen('explorer /select,"%s"' % p)
            self.root.after(150, self.close)
            return
        self.run(p)

    def key(self, e):
            if not isinstance(e.widget, tk.Misc) or e.widget.winfo_toplevel() is not self.root:
                return
            if isinstance(e.widget, tk.Entry) and e.widget is not self.entry:
                return
            ctrl, typing = e.state & 4, e.widget is self.entry
            if ctrl and e.keycode == 65 and not typing:     # Ctrl+A в любой раскладке
                kids = self.list.get_children()
                if kids:
                    self.list.focus_set()
                    self.list.selection_set(kids)
                    self.status["text"] = "Выделено файлов: %d" % len(kids)
                return "break"
            elif ctrl and e.keycode == 67 and not typing:   # Ctrl+C в любой раскладке
                if self.root.focus_get() is self.list and self.list.selection():
                    paths = [self.rows[r] for r in self.list.selection() if r in self.rows]
                    if paths:
                        self.root.clipboard_clear()
                        self.root.clipboard_append("\n".join(paths))
                        self.status["text"] = "Скопировано путей: %d" % len(paths)
                return "break"
            elif ctrl and e.keycode == 70:                  # Ctrl+F в любой раскладке
                self.entry.focus_set(); self.entry.select_range(0, "end")
            elif ctrl and 49 <= e.keycode <= 57:            # Ctrl+1…9
                files = [p for i in self.d["favs"]
                         for p in (i["items"] if isinstance(i, dict) else [i]) if is_prog(p)]
                if e.keycode - 49 < len(files): self.run(files[e.keycode - 49])
            elif e.keysym == "F2" and not typing:
                w = self.fav if self.root.focus_get() is self.fav else self.list
                s = w.selection()
                if s: self.start_rename(w, s[0])
            elif e.keysym == "F5": self.scan(True)
            elif e.keysym == "Escape":
                self.folder = ""
                if self.tree.selection():
                    self.tree.selection_remove(self.tree.selection())
                self.find.set("")
                self.fill_list()
                self.list.focus_set()
            elif e.keysym == "Return":
                if typing:
                    if self.rows: self.run(next(iter(self.rows.values())))
                elif e.widget in (self.list, self.fav): self.run_selected()
            elif not typing and not ctrl and e.char.isprintable() and e.char.strip():
                self.entry.focus_set(); self.entry.insert("end", e.char)

    # ---------- запуск ----------
    def python_for(self, path):
            exe = "pythonw.exe" if path.lower().endswith(".pyw") else "python.exe"
            custom = self.d.get("python", "")
            if custom:
                cand = os.path.join(custom, exe) if os.path.isdir(custom) else custom
                if os.path.isfile(cand):
                    return cand

            roots_low = [os.path.normpath(r).lower() for r in self.d["roots"]]
            skip_set = {s.lower() for s in self.d.get("skip", [])}
            d = os.path.dirname(path)
            while True:
                d_low = os.path.normpath(d).lower()
                if d_low in roots_low:
                    break
                for v in (".venv", "venv"):
                    vdir = os.path.join(d, v)
                    if vdir.lower() in skip_set:
                        continue
                    p = os.path.join(vdir, "Scripts", exe)
                    if os.path.isfile(p):
                        return p
                up = os.path.dirname(d)
                if up == d or not any(
                        d_low.startswith(r + os.sep) for r in roots_low):
                    break
                d = up

            local_py = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Python")
            if os.path.isdir(local_py):
                cands = []
                for name in os.listdir(local_py):
                    base = os.path.join(local_py, name)
                    cand = os.path.join(base, exe)
                    if os.path.isfile(cand):
                        sp = os.path.join(base, "Lib", "site-packages")
                        pkgs = len(os.listdir(sp)) if os.path.isdir(sp) else 0
                        cands.append((pkgs, name, cand))
                if cands:
                    cands.sort(reverse=True)
                    return cands[0][2]

            return exe

    def run_selected(self):
        p = self.current()
        if p: self.run(p)

    def run(self, path):
            if os.path.isdir(path):
                os.startfile(path); return
            if not os.path.isfile(path):
                self.status["text"] = "Файл не найден: " + path; return
            cwd = os.path.dirname(path)
            try:
                if path.lower().endswith(".exe"):
                    ok = sh.ShellExecuteW(None, "open", path, "", cwd, 1)
                else:
                    py = self.python_for(path)
                    if path.lower().endswith(".py"):   # при ошибке консоль не закроется
                        params = '/c ""%s" "%s" || pause"' % (py, path)
                        ok = sh.ShellExecuteW(None, "open", "cmd.exe", params, cwd, 1)
                    else:
                        ok = sh.ShellExecuteW(None, "open", py, '"%s"' % path, cwd, 1)
                if (ok or 0) <= 32: raise OSError("код %s" % ok)
            except OSError as ex:
                self.status["text"] = "Не запущено: %s" % ex; return
            prev = self.d["stats"].get(path, 0)
            new_cnt = (prev[0] if isinstance(prev, list) else prev) + 1
            self.d["stats"][path] = new_cnt
            for row_id, p in self.rows.items():
                if p == path:
                    self.list.set(row_id, "runs", str(new_cnt))
            self.status["text"] = "Запущено: " + path
            self.close()

    def profile(self):
            pass

    # ---------- меню ----------
    def popup(self, e, items):
        m = tk.Menu(self.root, tearoff=0, bg=PAPER, fg=INK)
        for label, cmd in items: m.add_command(label=label, command=cmd)
        m.tk_popup(e.x_root, e.y_root)

    def file_menu(self, e):
            w = e.widget
            row = w.identify_row(e.y)
            if not row: return
            if row not in w.selection():
                w.selection_set(row)
            w.focus_set()

            if w is self.list and len(w.selection()) > 1:
                sel_paths = [self.rows[r] for r in w.selection() if r in self.rows]
                def copy_selected():
                    self.root.clipboard_clear()
                    self.root.clipboard_append("\n".join(sel_paths))
                    self.status["text"] = "Скопировано путей: %d" % len(sel_paths)

                def hide_selected():
                    for item in sel_paths:
                        il = item.lower()
                        if il not in self.d["skip"]:
                            self.d["skip"].append(il)
                        for b in self.boxes():
                            if item in b: b.remove(item)
                    self.fill_favs(); self.save(); self.scan()

                self.popup(e, [
                    ("Копировать пути (%d)" % len(sel_paths), copy_selected),
                    ("Не показывать выбранные (%d)" % len(sel_paths), hide_selected)
                ])
                return

            p = self.selected(w)
            if not p:
                if self.fmap.get(row, ("",))[0] == "group":
                    self.popup(e, [("Удалить группу", self.unfav)])
                return

            def hide_file(by_name=False):
                target = os.path.basename(p).lower() if by_name else p.lower()
                if target not in self.d["skip"]:
                    self.d["skip"].append(target)
                for b in self.boxes():
                    for item in list(b):
                        if (by_name and os.path.basename(item).lower() == target) or item.lower() == p.lower():
                            b.remove(item)
                self.fill_favs(); self.save(); self.scan()

            name = os.path.basename(p)
            items = [("Запустить", lambda: self.run(p)),
                     ("Открыть папку", lambda: subprocess.Popen('explorer /select,"%s"' % p)),
                     ("Копировать путь", lambda: (self.root.clipboard_clear(),
                                                  self.root.clipboard_append(p))),
                     ("В избранное", lambda: self.put_fav(p))]
            if p.lower().endswith((".py", ".pyw")):
                items.append(("Редактировать", lambda: subprocess.Popen(["notepad.exe", p])))
            if w is self.list:
                items.append(("Не показывать", lambda: hide_file(False)))
                items.append(("Не показывать все " + name, lambda: hide_file(True)))
            if w is self.fav:
                items.append(("Убрать из избранного", self.unfav))
                if not os.path.exists(p):
                    items.append(("Указать новый путь…", lambda: self.relocate(p)))
            self.popup(e, items)

    def relocate(self, old):
            new = filedialog.askopenfilename(filetypes=[("Программы", "*.py *.pyw *.exe")])
            if not new: return
            new = os.path.normpath(new)
            for b in self.boxes():
                if old in b: b[b.index(old)] = new
            if old in self.d["stats"]:
                self.d["stats"][new] = self.d["stats"].pop(old)
            self.fill_favs(); self.save()

    def tree_menu(self, e):
        row = self.tree.identify_row(e.y)
        if not row: return
        p = self.tmap[row]

        def remove():
            self.d["roots"].remove(p); self.d["cache"].pop(p, None)
            self.fill_tree(); self.save(); self.save_cache(); self.scan()

        def skip():
            self.d["skip"].append(p.lower()); self.save(); self.scan()

        items = [("Открыть в Проводнике", lambda: os.startfile(p))]
        items.append(("Убрать из сканирования", remove) if p in self.d["roots"]
                     else ("Не сканировать", skip))
        self.popup(e, items)

    def edit_skip(self):
            w = tk.Toplevel(self.root)
            w.title("Исключения")
            w.geometry("860x620")
            w.configure(bg=PAPER)
            w.transient(self.root)
            w.grab_set()

            top = ttk.Frame(w)
            top.pack(side="top", fill="x", padx=10, pady=8)
            ttk.Label(top, text="Поиск:").pack(side="left", padx=(0, 6))
            q_var = tk.StringVar()
            q_ent = ttk.Entry(top, textvariable=q_var)
            q_ent.pack(side="left", fill="x", expand=True)

            vars_map = {}
            for item in self.d["skip"]:
                vars_map[item] = tk.BooleanVar(value=True)

            def is_file_rule(s):
                sl = s.lower()
                return sl.endswith(EXT) or os.path.isfile(s)

            def show_all_files():
                for item, var in vars_map.items():
                    if is_file_rule(item):
                        var.set(False)

            def paste_from_clip():
                try:
                    raw = self.root.clipboard_get()
                except Exception:
                    return
                added = 0
                for line in raw.splitlines():
                    s = line.strip().strip('"').strip("'").lower()
                    if not s or s.startswith("#"):
                        continue
                    if s in vars_map:
                        vars_map[s].set(True)
                    else:
                        vars_map[s] = tk.BooleanVar(value=True)
                        added += 1
                render()
                w.title("Исключения (добавлено из буфера: %d)" % added)

            ttk.Button(top, text="+ Из буфера", command=paste_from_clip).pack(side="left", padx=(8, 0))
            ttk.Button(top, text="Показать все файлы", command=show_all_files).pack(side="left", padx=(6, 0))

            bot = ttk.Frame(w)
            bot.pack(side="bottom", fill="x", padx=10, pady=8)
            ttk.Label(bot, text="Галочка стоит — скрыто; сняли — снова видно", foreground=MUTED).pack(side="left")

            pan = ttk.Panedwindow(w, orient="horizontal")
            pan.pack(fill="both", expand=True, padx=10)

            def make_pane(title):
                box = ttk.Frame(pan)
                ttk.Label(box, text=title, font=("Segoe UI", self.d["size"], "bold")).pack(anchor="w", pady=(0, 4))
                sub = ttk.Frame(box)
                sub.pack(fill="both", expand=True)
                cnv = tk.Canvas(sub, bg=PAPER, highlightthickness=0)
                sb = ttk.Scrollbar(sub, orient="vertical", command=cnv.yview)
                inner = ttk.Frame(cnv)
                inner.bind("<Configure>", lambda e: cnv.configure(scrollregion=cnv.bbox("all")))
                cnv.create_window((0, 0), window=inner, anchor="nw")
                cnv.configure(yscrollcommand=sb.set)
                sb.pack(side="right", fill="y")
                cnv.pack(side="left", fill="both", expand=True)
                pan.add(box, weight=1)
                return inner

            f_box = make_pane("Скрытые файлы")
            d_box = make_pane("Скрытые папки")

            def render(*_):
                for box in (f_box, d_box):
                    for child in box.winfo_children():
                        child.destroy()
                flt = q_var.get().lower().strip()
                for item, var in vars_map.items():
                    if flt and flt not in item.lower():
                        continue
                    target = f_box if is_file_rule(item) else d_box
                    cb = tk.Checkbutton(target, text=item, variable=var, bg=PAPER, fg=INK,
                                        activebackground=PAPER, selectcolor="#faf5e8",
                                        font=("Segoe UI", self.d["size"]), anchor="w")
                    cb.pack(fill="x", anchor="w", pady=1)

            q_var.trace_add("write", render)
            render()

            def apply_and_close():
                self.d["skip"] = [item for item, var in vars_map.items() if var.get()]
                w.destroy()
                self.save()
                self.scan()

            ttk.Button(bot, text="Отмена", command=w.destroy).pack(side="right", padx=(6, 0))
            ttk.Button(bot, text="Применить", command=apply_and_close).pack(side="right")
            q_ent.focus_set()

    # ---------- сохранение ----------
    def save(self):
            try:
                data = {k: v for k, v in self.d.items() if k not in ("cache", "prof")}
                with open(DB + ".tmp", "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
                os.replace(DB + ".tmp", DB)
            except OSError as ex:
                self.status["text"] = "Не сохранено: %s" % ex

    def remember(self):
        if self.root.state() != "withdrawn":
            self.d["geometry"] = self.root.geometry()
            try:
                self.d["sashes"] = [self.pan.sashpos(0), self.pan.sashpos(1)]
            except Exception:
                pass
        self.d["last_file"] = self.selected(self.list) or self.last_file
        self.d["sort_col"] = self.sort_col
        self.d["sort_rev"] = self.sort_rev
        if self.tmap:
            self.d["opened"] = [p for i, p in self.tmap.items() if self.tree.item(i, "open")]

    def save_cache(self):
        try:
            with open(CACHE + ".tmp", "w", encoding="utf-8") as f:
                json.dump(self.d["cache"], f, ensure_ascii=False)
            os.replace(CACHE + ".tmp", CACHE)
        except OSError:
            pass

    def _apply_sashes(self):
        if getattr(self, "_sashes_done", False):
            return
        self._sashes_done = True
        sashes = self.d.get("sashes")
        if sashes and len(sashes) == 2:
            def apply():
                self.root.update_idletasks()
                self.pan.sashpos(0, sashes[0])
                self.pan.sashpos(1, sashes[1])
            self.root.after(50, apply)


    def toggle_win(self):
        if self.root.state() == "withdrawn":
            self.root.attributes("-alpha", 1.0)
            self.root.deiconify()
            self._apply_sashes()
            self.root.lift()
            u32.SetForegroundWindow(self.hwnd)
            self.entry.focus_set()
            self.entry.select_range(0, "end")
        else:
            self.close()

    def quit_app(self):
        self.gen += 1
        self.remember()
        self.save()
        try:
            u32.UnregisterHotKey(self.hwnd, 1)
            sh.Shell_NotifyIconW(2, ctypes.byref(self.nid))  # NIM_DELETE
            if self.nid.hIcon:
                u32.DestroyIcon(self.nid.hIcon)
        except Exception:
            pass
        SetProc(self.hwnd, -4, self.old)
        self.root.destroy()


    def close(self):
        self.remember()
        self.save()
        self.root.withdraw()


if __name__ == "__main__":
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateMutexW.argtypes = [ctypes.c_void_p, W.BOOL, W.LPCWSTR]
    k32.CreateMutexW.restype = W.HANDLE
    u32.RegisterWindowMessageW.argtypes = [W.LPCWSTR]
    u32.RegisterWindowMessageW.restype = W.UINT
    u32.PostMessageW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM]

    WAKE_MSG = u32.RegisterWindowMessageW("Puscatel_WakeUp_Msg")
    _mutex = k32.CreateMutexW(None, False, "Local\\Puscatel_SingleInstance_Mutex")
    if ctypes.get_last_error() == 183:  # ERROR_ALREADY_EXISTS
        u32.PostMessageW(0xFFFF, WAKE_MSG, 0, 0)  # HWND_BROADCAST
        sys.exit(0)

    App().root.mainloop()
