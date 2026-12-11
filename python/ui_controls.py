"""
Contrôles stylés et gabarits de mise en page Sodio : interrupteurs animés, menus déroulants
arrondis, champs de saisie, listes sombres, barres de défilement fines, en-têtes et pieds de page.
"""
import tkinter as tk
from tkinter import ttk
from PIL import Image, ImageDraw, ImageTk
import ui_theme as T
from ui_kit import RoundCard, SS, _cache, _rgb, mix

_styles_ready = [False]


# ---------------------------------------------------------------- interrupteur
class Switch(tk.Canvas):
    """Interrupteur animé lié à une tk.BooleanVar."""
    STEPS = 6

    def __init__(self, parent, variable, command=None):
        self._sw, self._sh = T.S(46), T.S(26)
        super().__init__(parent, width=self._sw, height=self._sh, bg=parent.cget('bg'),
                         highlightthickness=0, bd=0, cursor='hand2')
        self._var, self._command = variable, command
        self._pos = 1.0 if variable.get() else 0.0
        self._job = None
        self._draw()
        self.bind('<Button-1>', self._toggle)
        self._var.trace_add('write', lambda *a: self._animate(1.0 if self._var.get() else 0.0))

    def _frame(self, t):
        key = ('sw', self._sw, self._sh, round(t * self.STEPS))
        if key not in _cache:
            w, h = self._sw * SS, self._sh * SS
            img = Image.new('RGBA', (w, h), (0, 0, 0, 0))
            d = ImageDraw.Draw(img)
            track = mix('#3A2A55', T.VIOLET, t)
            d.rounded_rectangle((0, 0, w - 1, h - 1), radius=h // 2, fill=_rgb(track) + (255,))
            m = int(h * 0.14)
            knob = h - 2 * m
            x = m + int((w - h) * t)
            d.ellipse((x, m, x + knob, m + knob), fill=_rgb(mix('#D9D2E6', T.GOLD, t)) + (255,))
            _cache[key] = ImageTk.PhotoImage(img.resize((self._sw, self._sh), Image.LANCZOS))
        return _cache[key]

    def _draw(self):
        self.delete('all')
        self.create_image(0, 0, anchor='nw', image=self._frame(self._pos))

    def _animate(self, target):
        if self._job:
            self.after_cancel(self._job)
        start = self._pos

        def step(i=1):
            if not self.winfo_exists():
                return
            self._pos = target if i >= self.STEPS else start + (target - start) * i / self.STEPS
            self._draw()
            self._job = self.after(12, lambda: step(i + 1)) if i < self.STEPS else None
        step()

    def _toggle(self, _event):
        self._var.set(not self._var.get())
        if self._command:
            self._command()


def switch_row(parent, text, variable, command=None, hint=None, bg=None):
    """Ligne « libellé + interrupteur » alignée proprement."""
    bg = bg or parent.cget('bg')
    row = tk.Frame(parent, bg=bg)
    left = tk.Frame(row, bg=bg)
    left.pack(side='left', fill='x', expand=True)
    tk.Label(left, text=text, font=T.f(10), fg=T.TEXT, bg=bg, anchor='w').pack(anchor='w')
    if hint:
        tk.Label(left, text=hint, font=T.f(8), fg=T.TEXT_MUTED, bg=bg, anchor='w').pack(anchor='w')
    Switch(row, variable, command).pack(side='right', padx=(T.S(12), 0))
    return row


# ---------------------------------------------------------------- contrôles ttk sombres
def _ensure_styles(widget):
    if _styles_ready[0]:
        return
    style = ttk.Style(widget)
    style.theme_use('clam')
    style.configure('Sodio.TCombobox', fieldbackground=T.BG_INPUT, background=T.BG_INPUT,
                    foreground=T.TEXT, arrowcolor=T.GOLD, bordercolor=T.BG_INPUT,
                    lightcolor=T.BG_INPUT, darkcolor=T.BG_INPUT, focuscolor=T.BG_INPUT,
                    borderwidth=0, relief='flat',
                    selectbackground=T.BG_INPUT, selectforeground=T.TEXT,
                    padding=(T.S(4), T.S(3)), arrowsize=T.S(14))
    style.map('Sodio.TCombobox',
              fieldbackground=[('readonly', T.BG_INPUT), ('focus', T.BG_INPUT)],
              background=[('active', T.BG_INPUT), ('readonly', T.BG_INPUT)],
              bordercolor=[('focus', T.BG_INPUT), ('hover', T.BG_INPUT)],
              lightcolor=[('focus', T.BG_INPUT), ('hover', T.BG_INPUT)],
              darkcolor=[('focus', T.BG_INPUT), ('hover', T.BG_INPUT)],
              arrowcolor=[('hover', T.GOLD_HOVER)],
              foreground=[('readonly', T.TEXT)],
              selectbackground=[('readonly', T.BG_INPUT)],
              selectforeground=[('readonly', T.TEXT)])

    for name, trough in (('Sodio.Vertical.TScrollbar', T.BG_CARD),
                         ('SodioMain.Vertical.TScrollbar', T.BG_MAIN)):
        style.layout(name, [('Vertical.Scrollbar.trough', {
            'sticky': 'ns', 'children': [('Vertical.Scrollbar.thumb', {'expand': '1', 'sticky': 'nswe'})]})])
        style.configure(name, troughcolor=trough, background='#3A2A55',
                        bordercolor=trough, lightcolor='#3A2A55', darkcolor='#3A2A55',
                        arrowsize=T.S(10), relief='flat')
        style.map(name, background=[('active', T.VIOLET)])
    _styles_ready[0] = True


def make_combo(parent, variable, values, width=20, command=None, bg=None):
    """Liste déroulante intégrée dans une carte arrondie assortie aux champs Sodio."""
    _ensure_styles(parent)
    card = RoundCard(parent, fill=T.BG_INPUT, border=T.BORDER, radius=10, pad=(8, 4), bg=bg)
    combo = ttk.Combobox(card.body, textvariable=variable, values=values, state='readonly',
                         width=width, style='Sodio.TCombobox', font=T.f(10))
    combo.pack(fill='x')

    def picked(_e=None):
        combo.selection_clear()
        card.set_border(T.BORDER)
        if command:
            command()

    combo.bind('<<ComboboxSelected>>', picked)
    combo.bind('<FocusIn>', lambda e: card.set_border(T.VIOLET))
    combo.bind('<FocusOut>', lambda e: card.set_border(T.BORDER))
    combo.bind('<Enter>', lambda e: card.set_border(T.VIOLET))
    combo.bind('<Leave>', lambda e: card.set_border(T.VIOLET if combo.focus_get() == combo else T.BORDER))
    card.combo = combo
    return card


def make_scrollbar(parent, command, on_main=False):
    _ensure_styles(parent)
    style = 'SodioMain.Vertical.TScrollbar' if on_main else 'Sodio.Vertical.TScrollbar'
    return ttk.Scrollbar(parent, orient='vertical', command=command, style=style)


def make_entry(parent, variable, show=None, mono=False, bg=None):
    """Champ de saisie arrondi ; le bord devient violet au focus. Retourne la carte (`.entry`)."""
    card = RoundCard(parent, fill=T.BG_INPUT, border=T.BORDER, radius=10, pad=(12, 8), bg=bg)
    entry = tk.Entry(card.body, textvariable=variable, show=show or '', bg=T.BG_INPUT, fg=T.TEXT,
                     insertbackground=T.GOLD, relief='flat', bd=0, highlightthickness=0,
                     selectbackground=T.VIOLET_DEEP, selectforeground=T.TEXT,
                     font=('Consolas', 11) if mono else T.f(11))
    entry.pack(fill='x')
    entry.bind('<FocusIn>', lambda e: card.set_border(T.VIOLET))
    entry.bind('<FocusOut>', lambda e: card.set_border(T.BORDER))
    card.entry = entry
    return card


def make_listbox(parent, bg=None):
    """Liste sombre avec barre de défilement fine. Retourne (frame, listbox)."""
    bg = bg or T.BG_CARD
    frame = tk.Frame(parent, bg=bg)
    sb = make_scrollbar(frame, None)
    sb.pack(side='right', fill='y')
    lb = tk.Listbox(frame, bg=bg, fg=T.TEXT, font=T.f(10), bd=0, highlightthickness=0,
                    selectbackground=T.VIOLET_DEEP, selectforeground=T.TEXT,
                    activestyle='none', exportselection=False, yscrollcommand=sb.set)
    lb.pack(side='left', fill='both', expand=True)
    sb.configure(command=lb.yview)
    return frame, lb


# ---------------------------------------------------------------- gabarits de page
def load_logo(size):
    key = ('logo', size)
    if key not in _cache:
        img = Image.open(T.ICON_PNG).convert('RGBA').resize((size, size), Image.LANCZOS)
        _cache[key] = ImageTk.PhotoImage(img)
    return _cache[key]


def build_header(parent, title, subtitle):
    header = tk.Frame(parent, bg=T.BG_SIDEBAR, padx=T.S(22), pady=T.S(16))
    header.pack(fill='x')
    row = tk.Frame(header, bg=T.BG_SIDEBAR)
    row.pack(anchor='w')
    try:
        tk.Label(row, image=load_logo(T.S(46)), bg=T.BG_SIDEBAR).pack(side='left', padx=(0, T.S(12)))
    except Exception:
        pass
    col = tk.Frame(row, bg=T.BG_SIDEBAR)
    col.pack(side='left')
    tk.Label(col, text=title, font=T.f(15, 'bold'), fg=T.GOLD, bg=T.BG_SIDEBAR).pack(anchor='w')
    tk.Label(col, text=subtitle, font=T.f(9), fg=T.VIOLET, bg=T.BG_SIDEBAR).pack(anchor='w')
    tk.Frame(parent, bg=T.BORDER, height=1).pack(fill='x')
    return header


def build_footer(parent):
    """Barre d'actions basse (à appeler AVANT de packer le corps expansible)."""
    tk.Frame(parent, bg=T.BORDER, height=1).pack(fill='x', side='bottom')
    footer = tk.Frame(parent, bg=T.BG_SIDEBAR, padx=T.S(22), pady=T.S(14))
    footer.pack(fill='x', side='bottom')
    return footer


def page(parent, title, subtitle=None):
    """Page de contenu : titre XL + sous-titre + emplacement `frame.header_right`."""
    frame = tk.Frame(parent, bg=T.BG_MAIN, padx=T.S(32), pady=T.S(26))
    head = tk.Frame(frame, bg=T.BG_MAIN)
    head.pack(fill='x')
    left = tk.Frame(head, bg=T.BG_MAIN)
    left.pack(side='left', fill='x', expand=True)
    tk.Label(left, text=title, font=T.f(18, 'bold'), fg=T.TEXT, bg=T.BG_MAIN).pack(anchor='w')
    if subtitle:
        tk.Label(left, text=subtitle, font=T.f(10), fg=T.TEXT_MUTED, bg=T.BG_MAIN).pack(anchor='w', pady=(T.S(2), 0))
    frame.header_right = tk.Frame(head, bg=T.BG_MAIN)
    frame.header_right.pack(side='right', anchor='n', pady=(T.S(4), 0))
    tk.Frame(frame, bg=T.BG_MAIN, height=T.S(16)).pack()
    return frame


def card_title(parent, text, hint=None, bg=None):
    """Titre de section dans une carte (blanc gras + indication discrète)."""
    bg = bg or parent.cget('bg')
    tk.Label(parent, text=text, font=T.f(11, 'bold'), fg=T.TEXT, bg=bg, anchor='w').pack(anchor='w')
    if hint:
        tk.Label(parent, text=hint, font=T.f(9), fg=T.TEXT_MUTED, bg=bg, anchor='w').pack(anchor='w', pady=(T.S(1), 0))
