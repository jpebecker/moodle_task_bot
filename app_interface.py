import web_functions as functions
import bisect
import csv
import ctypes
import logging
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, font as tkfont
from pathlib import Path
from datetime import datetime
import keyring
from selenium import webdriver
from selenium.webdriver.chrome.options import Options

# ─────────────────────────────────────────────────────────────────────────────
# Logging
# ─────────────────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────────────────────
# Appearance — follows the Windows light/dark setting
# ─────────────────────────────────────────────────────────────────────────────
def system_uses_light_theme() -> bool:
    """Read the Windows "app mode" setting.  Dark on other platforms or on error."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as key:
            return winreg.QueryValueEx(key, "AppsUseLightTheme")[0] == 1
    except (ImportError, OSError):
        return False


# Contrast (WCAG) of each text colour on its surfaces is noted beside it.
PALETTES = {
    "dark": {
        "bg":           "#1C1B1A",   # Window
        "surface":      "#242322",   # Fields, table
        "surface_alt":  "#2B2927",   # Alternate table rows, hover
        "border":       "#3A3836",
        "text":         "#F2EFEA",   # 15.0:1 on bg, 12.6:1 on surface_alt
        "text_dim":     "#A8A29B",   # 6.8:1 on bg, 5.7:1 on surface_alt
        "accent":       "#F98012",   # Moodle orange: primary action, progress, selection only
        "accent_hover": "#FF9A40",
        "on_accent":    "#1C1B1A",   # 6.7:1 on accent (white would be 2.7:1)
        "danger":       "#FF8A80",   # Overdue — 6.4:1 on surface_alt
    },
    "light": {
        "bg":           "#F6F5F3",
        "surface":      "#FFFFFF",
        "surface_alt":  "#F3F1EE",
        "border":       "#DDD9D4",
        "text":         "#1C1B1A",   # 15.8:1 on bg
        "text_dim":     "#5E5953",   # 6.4:1 on bg, 6.2:1 on surface_alt
        "accent":       "#B84D00",   # Deeper orange so white text passes: 5.1:1
        "accent_hover": "#A04300",
        "on_accent":    "#FFFFFF",
        "danger":       "#B3261E",   # 5.8:1 on surface_alt
    },
}
# shortcut: theme is read once at startup, restart to follow a change; upgrade if users ask.
IS_DARK = not system_uses_light_theme()
T = dict(PALETTES["dark" if IS_DARK else "light"])

# ─────────────────────────────────────────────────────────────────────────────
# Credentials storage — OS keychain (Windows Credential Manager on Windows)
# ─────────────────────────────────────────────────────────────────────────────
KEYRING_SERVICE = "MoodleBot"
KEYRING_ENTRY   = "login"        # Stored value: "<user>\n<password>"
LEGACY_CRED_DIR = Path.home() / "Documents" / "Moodle_Credentials"

# Deadlines keep their time; this is the export format.
DATE_FMT = "%d/%m/%Y %H:%M"
ICON_PATH = Path(__file__).parent / "assets" / "iconeApp.ico"  # Also valid inside a PyInstaller bundle

WEEKDAYS = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]
STATUS_LABEL = {"enviado": "✓  Enviada", "pendente": "○  Pendente", "atrasado": "✕  Atrasada"}


# ─────────────────────────────────────────────────────────────────────────────
# Formatting helpers
# ─────────────────────────────────────────────────────────────────────────────
def time_left(due: datetime, now: datetime) -> str:
    """Relative deadline in Portuguese: "em 5 h", "em 2 dias", "há 1 dia"."""
    minutes = int((due - now).total_seconds() // 60)
    future, minutes = minutes >= 0, abs(minutes)
    if minutes < 60:
        amount = f"{max(minutes, 1)} min"
    elif minutes < 24 * 60:
        amount = f"{minutes // 60} h"
    else:
        days = minutes // (24 * 60)
        amount = f"{days} dia{'s' if days != 1 else ''}"
    return f"em {amount}" if future else f"há {amount}"


def format_due(due: datetime, now: datetime) -> str:
    """Short deadline for the table: "sex 04/12 · 23:59", with the year only when it differs."""
    date = due.strftime("%d/%m" if due.year == now.year else "%d/%m/%Y")
    return f"{WEEKDAYS[due.weekday()]} {date} · {due:%H:%M}"


def status_label(status: str, tag: str) -> str:
    """Symbol + word for the Status column, so meaning never rests on colour alone."""
    s = status.lower()
    if "com atraso" in s:
        return "✓  Enviada com atraso"
    if tag == "atrasado" and "envio" not in s and "enviado" not in s:
        return "?  Sem status"
    return STATUS_LABEL[tag]


def set_dark_titlebar(window):
    """
    Match the Windows title bar to the dark palette via the DWM API.
    No-op in light mode, on other platforms, or on older Windows builds.
    """
    if not IS_DARK:
        return
    try:
        hwnd = ctypes.windll.user32.GetParent(window.winfo_id())
        value = ctypes.c_int(1)
        # DWMWA_USE_IMMERSIVE_DARK_MODE = 20 (Windows 11 / recent Windows 10)
        if ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(value), ctypes.sizeof(value)):
            # Fallback: attribute 19 (Windows 10 builds 19041-19042)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 19, ctypes.byref(value), ctypes.sizeof(value))
    except Exception:
        pass  # No-op on non-Windows platforms


# ─────────────────────────────────────────────────────────────────────────────
# Widget helpers — paddings use Tk point units ("12p") so they scale with DPI
# ─────────────────────────────────────────────────────────────────────────────
def _button(parent, text, command, primary=False):
    """Flat button with hover colour and a visible keyboard-focus ring."""
    bg     = T["accent"]       if primary else T["surface_alt"]
    bg_hov = T["accent_hover"] if primary else T["border"]
    fg     = T["on_accent"]    if primary else T["text"]
    btn = tk.Button(
        parent, text=text, command=command,
        bg=bg, fg=fg, activebackground=bg_hov, activeforeground=fg,
        disabledforeground=T["text_dim"],
        font=T["font_button"], bd=0, relief=tk.FLAT, cursor="hand2",
        padx="12p", pady="5p",
        highlightthickness=2, highlightbackground=T["bg"], highlightcolor=T["text"],
    )
    btn.bind("<Enter>", lambda e: btn["state"] != tk.DISABLED and btn.config(bg=bg_hov))
    btn.bind("<Leave>", lambda e: btn.config(bg=bg))
    btn.bind("<Return>", lambda e: btn.invoke())
    return btn


def _link(parent, text, command):
    """Quiet text-only button for secondary actions, so the primary button stands alone."""
    btn = tk.Button(
        parent, text=text, command=command,
        bg=T["bg"], fg=T["text_dim"], activebackground=T["bg"], activeforeground=T["text"],
        font=T["font_button"], bd=0, relief=tk.FLAT, cursor="hand2", padx="4p", pady="2p",
        highlightthickness=1, highlightbackground=T["bg"], highlightcolor=T["text"],
    )
    btn.bind("<Enter>", lambda e: btn.config(fg=T["text"]))
    btn.bind("<Leave>", lambda e: btn.config(fg=T["text_dim"]))
    btn.bind("<Return>", lambda e: btn.invoke())
    return btn


def _entry(parent, show=None):
    """Flat text field with a border that turns accent-coloured on focus."""
    return tk.Entry(
        parent, show=show, width=30,
        bg=T["surface"], fg=T["text"], insertbackground=T["text"],
        disabledbackground=T["surface_alt"], disabledforeground=T["text_dim"],
        relief=tk.FLAT, bd=0, font=T["font_body"],
        highlightthickness=1, highlightbackground=T["border"], highlightcolor=T["accent"],
    )


def _check(parent, text, variable):
    """Checkbox in the window palette with a visible keyboard-focus ring."""
    return tk.Checkbutton(
        parent, text=text, variable=variable,
        bg=T["bg"], fg=T["text"], selectcolor=T["surface"],
        activebackground=T["bg"], activeforeground=T["text"],
        font=T["font_body"], bd=0, cursor="hand2", anchor="w",
        highlightthickness=1, highlightbackground=T["bg"], highlightcolor=T["text"],
    )


def _label(parent, text, role="body", dim=False, **kw):
    """Label using a type-scale role: title, heading, body, caption."""
    return tk.Label(parent, text=text, font=T[f"font_{role}"], bg=kw.pop("bg", T["bg"]),
                    fg=T["text_dim"] if dim else T["text"], justify="left", anchor="w", **kw)


# ─────────────────────────────────────────────────────────────────────────────
# Main application class
# ─────────────────────────────────────────────────────────────────────────────
class App(tk.Tk):
    """
    Root Tkinter window for MoodleBot.

    Manages the full application lifecycle: login screen, scraping progress
    screen, results table, notes tab, and help screen.  All browser
    automation is delegated to :mod:`web_functions` and executed on a
    background daemon thread to keep the UI responsive.
    """

    def __init__(self):
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)  # Crisp text on scaled displays
        except Exception:
            pass  # Not Windows, or older than 8.1
        super().__init__()
        self._load_fonts()
        self.resizable(False, False)
        self.configure(bg=T["bg"])
        self._apply_ttk_style()

        # UI state references
        self.user_entry           = None
        self.username             = None
        self.pass_entry           = None
        self.main_title           = None
        self.description          = None
        self.save_credentials_var = None
        self.all_time_var         = None
        self.show_browser_var     = None
        self.main_browser         = None
        self.table                = None
        self.all_activities       = []
        self.clear_btn            = None
        self.notes_text           = None
        self.status_bar           = None   # Inline status label on the login screen
        self.progress_bar         = None
        self._subject_total       = 0

        try:
            self.iconbitmap(ICON_PATH)
        except Exception:
            pass  # Missing icon does not prevent the application from starting

        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.create_main_ui()
        self.after(10, lambda: set_dark_titlebar(self))

    # ── Theme ────────────────────────────────────────────────────────────────
    def _load_fonts(self):
        """Pick Windows 11's Segoe UI Variable when installed, else classic Segoe UI."""
        families = set(tkfont.families(self))

        def pick(*names):
            return next((n for n in names if n in families), "Segoe UI")

        display = pick("Segoe UI Variable Display Semib", "Segoe UI Semibold")
        strong  = pick("Segoe UI Variable Text Semibold", "Segoe UI Semibold")
        text    = pick("Segoe UI Variable Text")
        small   = pick("Segoe UI Variable Small")
        T.update(
            font_title=(display, 20),     # Screen headline
            font_heading=(strong, 12),    # Section titles
            font_button=(strong, 10),
            font_body=(text, 11),         # Fields, table rows, notes
            font_strong=(strong, 11),
            font_caption=(small, 9),      # Hints, table headings
        )

    def _apply_ttk_style(self):
        """Theme the ttk widgets (Notebook, Treeview, Scrollbar, Progressbar)."""
        px = self.winfo_pixels
        style = ttk.Style(self)
        style.theme_use("clam")
        flat = dict(bordercolor=T["bg"], lightcolor=T["bg"], darkcolor=T["bg"], borderwidth=0)

        style.configure("TNotebook", background=T["bg"], tabmargins=(px("12p"), px("8p"), 0, 0), **flat)
        style.configure("TNotebook.Tab", background=T["bg"], foreground=T["text_dim"],
                        font=T["font_strong"], padding=(px("10p"), px("5p")), **flat)
        style.map("TNotebook.Tab",  # Override clam's raised, outlined selected tab
                  background=[("selected", T["surface_alt"]), ("active", T["surface_alt"])],
                  foreground=[("selected", T["text"]), ("active", T["text"])],
                  lightcolor=[("selected", T["surface_alt"])], bordercolor=[("selected", T["surface_alt"])],
                  expand=[("selected", (0, 0, 0, 0))])

        style.configure("Moodle.Treeview", background=T["surface"], foreground=T["text"],
                        fieldbackground=T["surface"], rowheight=px("22p"), font=T["font_body"],
                        bordercolor=T["border"], lightcolor=T["surface"], darkcolor=T["surface"])
        style.configure("Moodle.Treeview.Heading", background=T["surface"], foreground=T["text_dim"],
                        font=T["font_caption"], relief=tk.FLAT, padding=(px("6p"), px("4p")),
                        bordercolor=T["border"], lightcolor=T["surface"], darkcolor=T["surface"])
        style.map("Moodle.Treeview.Heading", background=[("active", T["surface_alt"])])
        style.map("Moodle.Treeview", background=[("selected", T["accent"])],
                  foreground=[("selected", T["on_accent"])])

        style.configure("Moodle.Vertical.TScrollbar", background=T["surface_alt"], troughcolor=T["surface"],
                        arrowcolor=T["text_dim"], bordercolor=T["surface"],
                        lightcolor=T["surface_alt"], darkcolor=T["surface_alt"], arrowsize=px("9p"))
        style.map("Moodle.Vertical.TScrollbar", background=[("active", T["border"])])

        style.configure("Moodle.Horizontal.TProgressbar", troughcolor=T["surface_alt"], background=T["accent"],
                        bordercolor=T["surface_alt"], lightcolor=T["accent"], darkcolor=T["accent"],
                        thickness=px("3p"))

    def _new_screen(self, title: str, resizable: bool = False):
        """Clear the window and reset its size so it fits the next screen's content."""
        for widget in self.winfo_children():
            widget.destroy()
        self.unbind("<Escape>")
        self.title(title)
        self.resizable(resizable, resizable)
        self.minsize(1, 1)
        self.geometry("")  # Natural size: never clips content at 125-200 % display scaling
        self.after(10, lambda: set_dark_titlebar(self))

    # ── Login screen ──────────────────────────────────────────────────────────
    def create_main_ui(self):
        """Build and display the login screen, clearing any existing widgets."""
        self._new_screen("MoodleBot")
        self.all_activities = []
        wrap = self.winfo_pixels("250p")

        page = tk.Frame(self, bg=T["bg"])
        page.pack(fill=tk.BOTH, expand=True, padx="20p", pady=("16p", "18p"))

        header = tk.Frame(page, bg=T["bg"])
        header.pack(fill=tk.X)
        _label(header, "MoodleBot", "title").pack(side=tk.LEFT)
        _link(header, "Ajuda", self.show_faq_screen).pack(side=tk.RIGHT, anchor="n")
        _label(page, "Seus prazos do Moodle UFSC em uma lista só.", dim=True,
               wraplength=wrap).pack(fill=tk.X, pady=("2p", "16p"))

        # Credentials form
        _label(page, "Usuário", "caption", dim=True).pack(fill=tk.X)
        self.user_entry = _entry(page)
        self.user_entry.pack(fill=tk.X, ipady="4p", pady=("3p", "10p"))

        _label(page, "Senha", "caption", dim=True).pack(fill=tk.X)
        pass_row = tk.Frame(page, bg=T["bg"])
        pass_row.pack(fill=tk.X, pady=("3p", "12p"))
        self.pass_entry = _entry(pass_row, show="•")
        self.pass_entry.pack(side=tk.LEFT, expand=True, fill=tk.X, ipady="4p")
        self._eye_btn = _link(pass_row, "Mostrar", self._toggle_password)
        self._eye_btn.pack(side=tk.LEFT, padx=("6p", 0))

        self.save_credentials_var = tk.BooleanVar()
        self.all_time_var         = tk.BooleanVar()
        self.show_browser_var     = tk.BooleanVar()
        for text, var in [("Lembrar meu login",                    self.save_credentials_var),
                          ("Incluir tarefas vencidas",             self.all_time_var),
                          ("Mostrar o navegador durante a busca",  self.show_browser_var)]:
            _check(page, text, var).pack(fill=tk.X)

        self._login_btn = _button(page, "Entrar", self.check_login, primary=True)
        self._login_btn.pack(fill=tk.X, pady=("16p", 0))

        # Inline status label (replaces modal messageboxes for transient feedback)
        self.status_bar = _label(page, "", "caption", dim=True, wraplength=wrap)
        self.status_bar.pack(fill=tk.X, pady=("6p", 0))

        # Holds the "forget saved login" button (populated by load_credentials)
        self.cred_frame = tk.Frame(page, bg=T["bg"])
        self.cred_frame.pack(fill=tk.X)
        self.clear_btn = None

        for entry in (self.user_entry, self.pass_entry):
            entry.bind("<Return>", lambda e: self.check_login())

        self.load_credentials()
        (self._login_btn if self.user_entry.get() else self.user_entry).focus_set()

    def _toggle_password(self):
        """Toggle password field visibility between masked and plain text."""
        visible = self.pass_entry.cget("show") == ""
        self.pass_entry.config(show="•" if visible else "")
        self._eye_btn.config(text="Mostrar" if visible else "Ocultar")

    def _set_status(self, msg: str, color: str = None):
        """
        Update the inline status label on the login screen from any thread.

        Args:
            msg:   Text to display.
            color: Hex colour for the label; defaults to ``T["text_dim"]``.
        """
        def _do():
            if self.status_bar and self.status_bar.winfo_exists():
                self.status_bar.config(text=msg, fg=color or T["text_dim"])
        self.after(0, _do)

    def _quit_browser(self):
        """Close the shared Chrome instance, if any.  Safe to call twice."""
        browser, self.main_browser = self.main_browser, None
        if browser:
            try:
                browser.quit()
            except Exception:
                pass  # Chrome may already be gone (crashed or closed by the user)

    def _abort(self, msg: str):
        """Close the browser and return to the login screen showing *msg*.  Any thread."""
        self._quit_browser()
        self.after(0, self.create_main_ui)
        self._set_status(msg, T["danger"])  # Queued after create_main_ui, so it hits the new label

    def _on_close(self):
        """Window close: never leave a headless Chrome running in the background."""
        self._quit_browser()
        self.destroy()

    # ── Login logic ───────────────────────────────────────────────────────────
    def check_login(self):
        """
        Validate the form, then launch the login background thread.
        Shows inline status feedback on errors.
        """
        user     = self.user_entry.get().strip()
        password = self.pass_entry.get().strip()

        if not user or not password:
            self._set_status("Preencha usuário e senha para entrar.", T["danger"])
            (self.pass_entry if user else self.user_entry).focus_set()
            return

        self.username = user
        self.user_entry.config(state="disabled")
        self.pass_entry.config(state="disabled")
        self._set_status("Conectando ao Moodle…")
        save = self.save_credentials_var.get()  # Read now: the checkbox is destroyed with the login screen
        threading.Thread(target=self.run_login, args=(user, password, save), daemon=True).start()

    def run_login(self, user: str, password: str, save: bool):
        """
        Background thread: initialise the browser, authenticate with Moodle,
        and route the result to the appropriate UI handler.

        Args:
            user:     Plain-text username.
            password: Plain-text password.
            save:     Store the credentials in the OS keychain once Moodle accepts them.
        """
        self.after(0, self.show_logged_screen)
        try:
            self.main_browser = create_browser(self.show_browser_var.get())
            result = functions.login_moodle(
                active_browser=self.main_browser, user=user, secret=password
            )
        except Exception:
            logger.exception("Falha ao iniciar o navegador ou conectar ao Moodle.")
            self._abort("Não foi possível conectar ao Moodle. Confira se o Chrome está "
                        "instalado e se há internet, e tente de novo.")
            return

        if result["status"] == "error":
            logger.warning("Falha no login.")
            self._abort("Usuário ou senha incorretos.")
            return

        if save:  # Only after Moodle accepted them, so a typo never overwrites a good login
            try:
                keyring.set_password(KEYRING_SERVICE, KEYRING_ENTRY, f"{user}\n{password}")
            except Exception:
                logger.exception("Erro ao salvar credenciais.")

        if result["status"] == "multiple_ids":
            self.after(0, lambda: self.show_curriculum_opt(result["data"]))
        else:
            self.loop_subject(result["data"])

    # ── Results screen ────────────────────────────────────────────────────────
    def show_logged_screen(self):
        """
        Replace the login screen with the scraping progress screen,
        including the results Treeview, progress bar, and notes tab.
        """
        self._new_screen("MoodleBot — Atividades", resizable=True)
        px = self.winfo_pixels
        self.geometry(f"{px('720p')}x{px('420p')}")
        self.minsize(px("480p"), px("280p"))

        notebook = ttk.Notebook(self)
        notebook.pack(fill=tk.BOTH, expand=True)

        # ── Activities tab
        act_frame = tk.Frame(notebook, bg=T["bg"])

        top = tk.Frame(act_frame, bg=T["bg"])
        top.pack(fill=tk.X, padx="16p", pady=("14p", "8p"))
        self._export_btn = _button(top, "Exportar CSV", self._export_csv)
        self._export_btn.pack(side=tk.RIGHT, anchor="n")
        self._export_btn.config(state=tk.DISABLED)  # Enabled when scraping completes
        self.main_title = _label(top, "Buscando atividades…", "title")
        self.main_title.pack(fill=tk.X)
        self.description = _label(top, "Entrando no Moodle…", dim=True)
        self.description.pack(fill=tk.X, pady=("2p", 0))

        self.progress_bar = ttk.Progressbar(act_frame, style="Moodle.Horizontal.TProgressbar",
                                            orient=tk.HORIZONTAL, mode="indeterminate")
        self.progress_bar.pack(fill=tk.X, padx="16p", pady=(0, "10p"))
        self.progress_bar.start(15)  # Indeterminate until the subject count is known

        # Results table, wrapped in a 1 px border
        table_frame = tk.Frame(act_frame, bg=T["border"], padx=1, pady=1)
        table_frame.pack(fill=tk.BOTH, expand=True, padx="16p", pady=(0, "16p"))

        columns = {  # id: (heading, width, anchor, stretch)
            "status":     ("Status",     "120p", tk.W, False),
            "prazo":      ("Prazo",      "110p", tk.W, False),
            "quando":     ("Quando",      "70p", tk.W, False),
            "tarefa":     ("Tarefa",     "220p", tk.W, True),
            "disciplina": ("Disciplina", "160p", tk.W, True),
        }
        self.table = ttk.Treeview(table_frame, style="Moodle.Treeview",
                                  columns=tuple(columns), show="headings")
        for col, (heading, width, anchor, stretch) in columns.items():
            self.table.heading(col, text=heading, anchor=tk.W)
            self.table.column(col, width=px(width), minwidth=px("50p"), anchor=anchor, stretch=stretch)

        self.table.tag_configure("enviado",  foreground=T["text_dim"])  # Done: recedes
        self.table.tag_configure("pendente", foreground=T["text"])
        self.table.tag_configure("atrasado", foreground=T["danger"])    # Red means overdue, nothing else
        self.table.tag_configure("odd",      background=T["surface_alt"])

        vsb = ttk.Scrollbar(table_frame, orient=tk.VERTICAL,
                            style="Moodle.Vertical.TScrollbar", command=self.table.yview)
        self.table.configure(yscrollcommand=vsb.set)
        vsb.pack(side=tk.RIGHT, fill=tk.Y)
        self.table.pack(fill=tk.BOTH, expand=True)

        notebook.add(act_frame, text="Atividades")

        # ── Notes tab
        notes_frame = tk.Frame(notebook, bg=T["bg"])
        bar = tk.Frame(notes_frame, bg=T["bg"])
        bar.pack(side=tk.BOTTOM, fill=tk.X, padx="16p", pady=(0, "16p"))
        _button(bar, "Salvar anotações", self.save_notes, primary=True).pack(side=tk.RIGHT)
        self._notes_hint = _label(bar, "Ctrl+S salva. Ficam só neste computador.", "caption", dim=True)
        self._notes_hint.pack(side=tk.LEFT)

        text_border = tk.Frame(notes_frame, bg=T["border"], padx=1, pady=1)
        text_border.pack(fill=tk.BOTH, expand=True, padx="16p", pady=("14p", "10p"))
        self.notes_text = tk.Text(
            text_border, wrap="word", undo=True,
            bg=T["surface"], fg=T["text"], insertbackground=T["text"],
            selectbackground=T["accent"], selectforeground=T["on_accent"],
            relief=tk.FLAT, bd=0, font=T["font_body"], padx="10p", pady="8p",
            highlightthickness=0, spacing1=2, spacing3=2,
        )
        self.notes_text.pack(fill=tk.BOTH, expand=True)
        self.notes_text.bind("<Control-s>", lambda e: (self.save_notes(), "break")[1])
        self.load_notes()
        notebook.add(notes_frame, text="Anotações")

    def _init_progress(self, total: int):
        """
        Switch the progress bar to determinate once the subject count is known.

        Args:
            total: Number of subjects to be scraped.
        """
        self._subject_total = total
        if self.progress_bar:
            self.progress_bar.stop()
            self.progress_bar.config(mode="determinate", maximum=max(total, 1), value=0)
        if self.description:
            self.description.config(text=f"0 de {total} disciplinas")

    def _step_progress(self, done: int, total: int, subject_name: str):
        """
        Advance the progress bar by one step and name the subject being read.

        Args:
            done:         Number of subjects processed so far.
            total:        Total number of subjects.
            subject_name: Name of the subject currently being processed.
        """
        if self.progress_bar:
            self.progress_bar.config(value=done - 1)
        if self.description:
            self.description.config(text=f"Disciplina {done} de {total} · {subject_name}")

    # ── CSV export ────────────────────────────────────────────────────────────
    def _export_csv(self):
        """
        Prompt the user for a save path and write all collected activities
        to a UTF-8 CSV file, sorted by due date.
        """
        if not self.all_activities:
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV", "*.csv"), ("Todos", "*.*")],
            initialfile=f"moodle_atividades_{datetime.today().strftime('%Y%m%d')}.csv",
        )
        if not path:
            return
        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as f:
                writer = csv.DictWriter(f, fieldnames=["Disciplina", "Tarefa", "Prazo", "Status"])
                writer.writeheader()
                writer.writerows(  # all_activities is already sorted by due date
                    {**a, "Prazo": a["Prazo"].strftime(DATE_FMT)} for a in self.all_activities
                )
            self._export_btn.config(text="✓  CSV salvo")
            self.after(2500, lambda: self._export_btn.winfo_exists()
                       and self._export_btn.config(text="Exportar CSV"))
        except Exception as e:
            messagebox.showerror("Não foi possível exportar",
                                 f"O arquivo não foi salvo: {e}\nEscolha outra pasta e tente de novo.")

    # ── Multiple curriculum selection ─────────────────────────────────────────
    def show_curriculum_opt(self, curriculum_numbers: list):
        """
        Display a modal Toplevel window listing all available curriculum
        numbers so the user can choose which Moodle account to access.

        Args:
            curriculum_numbers: List of ``(id, url)`` tuples from
                                :func:`web_functions.login_moodle`.
        """
        window = tk.Toplevel(self)
        window.title("Escolha a matrícula")
        window.configure(bg=T["bg"])
        window.resizable(False, False)
        window.transient(self)
        window.grab_set()
        window.after(10, lambda: set_dark_titlebar(window))

        def _cancel():
            window.destroy()
            self._abort("Seleção de matrícula cancelada.")
        window.protocol("WM_DELETE_WINDOW", _cancel)
        window.bind("<Escape>", lambda e: _cancel())

        page = tk.Frame(window, bg=T["bg"])
        page.pack(fill=tk.BOTH, padx="20p", pady="18p")
        _label(page, "Escolha a matrícula", "heading").pack(fill=tk.X)
        _label(page, "Sua conta tem mais de um vínculo ativo na UFSC.",
               dim=True).pack(fill=tk.X, pady=("2p", "12p"))
        buttons = []
        for uid, link in curriculum_numbers:
            btn = _button(page, uid, lambda l=link: self.select_identity(l, window))
            btn.pack(fill=tk.X, pady="2p")
            buttons.append(btn)
        _button(page, "Cancelar", _cancel).pack(anchor="e", pady=("12p", 0))
        if buttons:
            buttons[0].focus_set()

    def select_identity(self, user_link: str, window: tk.Toplevel):
        """
        Close the curriculum selection dialog and start the identity
        selection on a background thread.

        Args:
            user_link: Moodle URL for the chosen curriculum.
            window:    The Toplevel dialog to close.
        """
        window.destroy()
        threading.Thread(target=self._run_select_identity, args=(user_link,), daemon=True).start()

    def _run_select_identity(self, user_page: str):
        """
        Background thread: delegate curriculum selection to :mod:`web_functions`
        and begin the subject scraping loop on success.

        Args:
            user_page: Moodle URL for the chosen curriculum.
        """
        try:
            functions.select_curriculum_number(
                active_browser=self.main_browser, user_id_page=user_page)
            subjects = functions.get_subjects(self.main_browser)
        except Exception:
            logger.exception("Erro ao selecionar matrícula.")
            self._abort("Não foi possível abrir essa matrícula. Tente de novo.")
            return
        self.loop_subject(subjects)

    # ── Scraping loop ─────────────────────────────────────────────────────────
    def loop_subject(self, subjects_list: list | None):
        """
        Background thread: iterate over all subjects, collect activities,
        retrieve submission statuses, and post each result to the UI thread.
        Always closes the browser and finishes the UI, even after an error.

        Args:
            subjects_list: List of ``(name, url)`` tuples returned by
                           :func:`web_functions.get_subjects`, or ``None``
                           if the subject list failed to load.
        """
        if subjects_list is None:
            self._abort("Não foi possível carregar suas disciplinas. Tente de novo em instantes.")
            return

        logger.info("Disciplinas coletadas: %s", subjects_list)
        total = len(subjects_list)
        self.after(0, lambda: self._init_progress(total))
        failed = False
        try:
            for idx, (subject_name, subject_url) in enumerate(subjects_list, start=1):
                logger.info("Percorrendo: %s", subject_name)
                self.after(0, lambda n=subject_name, i=idx: self._step_progress(i, total, n))

                subject_activities = functions.get_activities(
                    active_browser=self.main_browser, subject_url=subject_url
                )
                if subject_activities is None:
                    logger.warning("%s: nenhum bloco encontrado.", subject_name)
                    continue
                selected = functions.loop_activities(
                    activities_list=subject_activities, all_time=self.all_time_var.get()
                )
                for name, url, due in selected:
                    task = {
                        "Disciplina": subject_name,
                        "Tarefa":     name,
                        "Prazo":      due,
                        "Status":     functions.get_activities_status(
                            active_browser=self.main_browser, activity_url=url),
                    }
                    self.after(0, lambda t=task: self.update_results(t))
        except Exception:
            logger.exception("Varredura interrompida.")
            failed = True
        finally:
            self._quit_browser()
            self.after(0, lambda: self.has_ended_ui(failed))

    def update_results(self, activity: dict):
        """
        Insert a newly collected activity into the internal list and the
        Treeview, both kept sorted by due date (ties keep arrival order).

        Args:
            activity: Dict with keys ``Disciplina``, ``Tarefa``, ``Prazo``
                      (a datetime) and ``Status``.
        """
        logger.info("Nova atividade: %s | %s", activity["Disciplina"], activity["Tarefa"])
        now = datetime.now()
        due = activity["Prazo"]
        tag = self._resolve_tag(activity["Status"], due)
        i = bisect.bisect_right(self.all_activities, due, key=lambda a: a["Prazo"])
        self.all_activities.insert(i, activity)
        self.table.insert(
            "", i,
            values=(status_label(activity["Status"], tag), format_due(due, now), time_left(due, now),
                    activity["Tarefa"], activity["Disciplina"]),
            tags=(tag,),
        )
        # Re-stripe: an insert in the middle shifts every row below it
        for n, row in enumerate(self.table.get_children()):
            self.table.item(row, tags=(self.table.item(row, "tags")[0],) + (("odd",) if n % 2 else ()))

    @staticmethod
    def _resolve_tag(status: str, prazo: datetime) -> str:
        """
        Map a submission status string and due date to a Treeview colour tag.

        Args:
            status: Submission status text from Moodle.
            prazo:  Due date as a datetime object.

        Returns:
            One of ``"enviado"``, ``"pendente"``, or ``"atrasado"``.
        """
        s = status.lower()
        if "nenhum envio" in s or "não enviado" in s:
            return "atrasado" if prazo < datetime.today() else "pendente"
        if "enviado" in s:  # Includes "enviado com atraso": done, nothing left to act on
            return "enviado"
        return "atrasado"

    def has_ended_ui(self, failed: bool = False):
        """
        Update the UI to reflect that scraping has completed: summarise what
        is pending, hide the progress bar, and enable CSV export.

        Args:
            failed: True when the scan stopped early; partial results stay visible.
        """
        n = len(self.all_activities)
        pending = [a for a in self.all_activities
                   if self._resolve_tag(a["Status"], a["Prazo"]) == "pendente"]  # Sorted: [0] is next
        if pending:
            headline = (f"{len(pending)} pendente{'s' if len(pending) != 1 else ''} · "
                        f"a próxima vence {time_left(pending[0]['Prazo'], datetime.now())}")
        elif n:
            headline = "Nada pendente"
        else:
            headline = "Nenhuma atividade com prazo"

        if failed:
            detail = "A busca parou antes do fim. Mostrando o que foi encontrado; entre de novo para tentar outra vez."
        else:
            detail = (f"{n} atividade{'s' if n != 1 else ''} em {self._subject_total} "
                      f"disciplina{'s' if self._subject_total != 1 else ''} · "
                      f"atualizado às {datetime.now():%H:%M}")

        if self.main_title:
            self.main_title.config(text=headline)
        if self.description:
            self.description.config(text=detail, fg=T["danger"] if failed else T["text_dim"])
        if self.progress_bar:
            self.progress_bar.stop()
            self.progress_bar.pack_forget()
        if self._export_btn and n:
            self._export_btn.config(state=tk.NORMAL)
        logger.info("Varredura concluída. %d atividades.", n)

    # ── Notes & credentials ───────────────────────────────────────────────────
    def get_notes_file_path(self) -> Path:
        """
        Return the path to the current user's notes file, creating the
        notes directory if it does not yet exist.
        """
        notes_dir = Path.home() / "Documents" / "Moodle_notes"
        notes_dir.mkdir(exist_ok=True)
        return notes_dir / f"{self.username}_notes.txt"

    def save_notes(self):
        """Persist the contents of the notes Text widget to disk."""
        try:
            with open(self.get_notes_file_path(), "w", encoding="utf-8") as f:
                f.write(self.notes_text.get("1.0", tk.END).strip())
            self._notes_hint.config(text=f"✓  Salvo às {datetime.now():%H:%M}", fg=T["text_dim"])
        except Exception as e:
            self._notes_hint.config(text=f"Não foi possível salvar: {e}", fg=T["danger"])

    def load_notes(self):
        """Populate the notes Text widget from the user's saved notes file."""
        try:
            notes_file = self.get_notes_file_path()
            if notes_file.exists():
                with open(notes_file, "r", encoding="utf-8") as f:
                    self.notes_text.insert("1.0", f.read())
                self.notes_text.edit_reset()  # Undo starts after the loaded text
        except Exception as e:
            logger.error("Erro ao carregar anotações: %s", e)

    def load_credentials(self):
        """
        Populate the login form with saved credentials, if available.
        Also renders the "forget saved login" button when an entry is found.
        """
        # One-time cleanup: v2 kept the Fernet key next to the encrypted password in Documents.
        for name in ("credentials.txt", "key.key"):
            (LEGACY_CRED_DIR / name).unlink(missing_ok=True)
        try:
            LEGACY_CRED_DIR.rmdir()
        except OSError:
            pass  # Missing, or holds files we did not create

        try:
            saved = keyring.get_password(KEYRING_SERVICE, KEYRING_ENTRY)
            if saved:
                user, pwd = saved.split("\n", 1)
                self.user_entry.insert(0, user)
                self.pass_entry.insert(0, pwd)
                self.save_credentials_var.set(True)
                self.clear_btn = _link(self.cred_frame, "Esquecer login salvo", self.clear_credentials)
                self.clear_btn.pack(pady=("6p", 0))
            else:
                logger.info("No saved credentials found.")
        except Exception:
            logger.warning("Could not load saved credentials.")

    def clear_credentials(self):
        """
        Delete the saved credentials from the OS keychain, then reset the
        form and inline status message.
        """
        try:
            keyring.delete_password(KEYRING_SERVICE, KEYRING_ENTRY)
            self.user_entry.delete(0, tk.END)
            self.pass_entry.delete(0, tk.END)
            self.save_credentials_var.set(False)
            if self.clear_btn:
                self.clear_btn.destroy()
                self.clear_btn = None
            self._set_status("✓  Login salvo apagado deste computador.")
            self.user_entry.focus_set()
        except Exception as e:
            messagebox.showerror("Não foi possível apagar", f"O login salvo não foi apagado: {e}")

    # ── Help screen ───────────────────────────────────────────────────────────
    def show_faq_screen(self):
        """Display how the bot works and the frequently asked questions."""
        self._new_screen("MoodleBot — Ajuda")
        wrap = self.winfo_pixels("380p")

        page = tk.Frame(self, bg=T["bg"])
        page.pack(fill=tk.BOTH, expand=True, padx="20p", pady=("16p", "18p"))
        header = tk.Frame(page, bg=T["bg"])
        header.pack(fill=tk.X, pady=(0, "8p"))
        _label(header, "Ajuda", "title").pack(side=tk.LEFT)
        back = _link(header, "← Voltar", self.create_main_ui)  # On top: reachable even on short screens
        back.pack(side=tk.RIGHT, anchor="n")
        back.focus_set()
        self.bind("<Escape>", lambda e: self.create_main_ui())

        _label(page, "Como funciona", "heading").pack(fill=tk.X, pady=(0, "4p"))
        steps = [
            "Entra na sua conta do Moodle UFSC.",
            "Abre cada disciplina do semestre atual.",
            "Separa as atividades que têm “Vencimento”.",
            "Abre cada uma e lê o status de envio.",
            "Mostra tudo por prazo, pronto para exportar em CSV.",
        ]
        for n, step in enumerate(steps, start=1):
            row = tk.Frame(page, bg=T["bg"])
            row.pack(fill=tk.X, pady="1p")
            _label(row, f"{n}", "strong", width=2).pack(side=tk.LEFT, anchor="n")
            _label(row, step, wraplength=wrap).pack(side=tk.LEFT, fill=tk.X)

        _label(page, "Perguntas frequentes", "heading").pack(fill=tk.X, pady=("10p", "2p"))
        faq_items = [
            ("Onde fica meu login salvo?",
             "No Gerenciador de Credenciais do Windows, e só depois de um login que deu certo. "
             "“Esquecer login salvo”, na tela de entrada, apaga."),
            ("O que faz “Incluir tarefas vencidas”?",
             "Mostra também as atividades cujo prazo já passou."),
            ("O que faz “Mostrar o navegador”?",
             "Abre o Chrome na tela para você acompanhar a busca."),
        ]
        for q, a in faq_items:
            _label(page, q, "strong", wraplength=wrap).pack(fill=tk.X, pady=("4p", 0))
            _label(page, a, dim=True, wraplength=wrap).pack(fill=tk.X)

        _label(page, "Os resultados podem conter erros e não substituem o Moodle.\n"
                     f"© {datetime.today().year} JpeBecker — Todos os direitos reservados.",
               "caption", dim=True, wraplength=wrap).pack(fill=tk.X, pady=("10p", 0))


# ─────────────────────────────────────────────────────────────────────────────
# Module-level utilities
# ─────────────────────────────────────────────────────────────────────────────
def create_browser(show_browser: bool = False) -> webdriver.Chrome:
    """
    Instantiate a configured Chrome WebDriver instance.

    A single browser is shared across the entire scraping session to
    preserve the authenticated Moodle cookie.

    Args:
        show_browser: When ``True``, Chrome runs in headed mode so the user
                      can observe the automation.  Defaults to headless.

    Returns:
        A ready-to-use ``webdriver.Chrome`` instance.
    """
    options = Options()
    options.add_argument("--disable-gpu")
    options.add_argument("--window-size=1920,1080")
    options.add_argument("--disable-dev-shm-usage")
    if not show_browser:
        options.add_argument("--headless")
    return webdriver.Chrome(options=options)  # Selenium Manager fetches the matching ChromeDriver
