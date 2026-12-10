"""
Composants graphiques Sodio : cartes arrondies et boutons à fondu anti-aliasés.
Toutes les formes sont pré-rendues avec supersampling PIL puis mises en cache : un clic
ou un survol ne recalcule rien de coûteux.
"""
import tkinter as tk
import tkinter.font as tkfont
from PIL import Image, ImageDraw, ImageTk
import ui_theme as T

SS = 4  # facteur de supersampling anti-alias
_cache = {}


# ---------------------------------------------------------------- couleurs
def _rgb(color):
    c = color.lstrip('#')
    return int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)


def mix(c1, c2, t):
    a, b = _rgb(c1), _rgb(c2)
    return '#%02X%02X%02X' % tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


# ---------------------------------------------------------------- formes en cache
def rr_image(w, h, r, fill):
    """Rectangle arrondi plein, anti-aliasé, mis en cache."""
    key = ('rr', w, h, r, fill)
    if key not in _cache:
        img = Image.new('RGBA', (w * SS, h * SS), (0, 0, 0, 0))
        ImageDraw.Draw(img).rounded_rectangle(
            (0, 0, w * SS - 1, h * SS - 1), radius=r * SS, fill=_rgb(fill) + (255,))
        _cache[key] = ImageTk.PhotoImage(img.resize((w, h), Image.LANCZOS))
    return _cache[key]


def _corners(r, fill, border, bw):
    """Quatre coins (haut-gauche, haut-droit, bas-gauche, bas-droit) anneau + remplissage."""
    key = ('corner', r, fill, border, bw)
    if key not in _cache:
        big = r * 2 * SS
        img = Image.new('RGBA', (big, big), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.ellipse((0, 0, big - 1, big - 1), fill=_rgb(border or fill) + (255,))
        if border:
            o = bw * SS
            d.ellipse((o, o, big - 1 - o, big - 1 - o), fill=_rgb(fill) + (255,))
        img = img.resize((r * 2, r * 2), Image.LANCZOS)
        boxes = ((0, 0, r, r), (r, 0, 2 * r, r), (0, r, r, 2 * r), (r, r, 2 * r, 2 * r))
        _cache[key] = tuple(ImageTk.PhotoImage(img.crop(b)) for b in boxes)
    return _cache[key]


def _paint_round_rect(canvas, w, h, r, fill, border, bw):
    """Dessine un rectangle arrondi (bord + remplissage) avec quelques rectangles + 4 coins."""
    r = max(2, min(r, w // 2, h // 2))
    rect = lambda x0, y0, x1, y1, c: canvas.create_rectangle(x0, y0, x1, y1, fill=c, outline='')
    if border:
        for box in ((r, 0, w - r + 1, h), (0, r, r + 1, h - r), (w - r, r, w, h - r)):
            rect(*box, border)
        for box in ((r, bw, w - r + 1, h - bw), (bw, r, r + 1, h - r), (w - r, r, w - bw, h - r)):
            rect(*box, fill)
    else:
        for box in ((r, 0, w - r + 1, h), (0, r, r + 1, h - r), (w - r, r, w, h - r)):
            rect(*box, fill)
    tl, tr, bl, br = _corners(r, fill, border, bw)
    canvas.create_image(0, 0, anchor='nw', image=tl)
    canvas.create_image(w - r, 0, anchor='nw', image=tr)
    canvas.create_image(0, h - r, anchor='nw', image=bl)
    canvas.create_image(w - r, h - r, anchor='nw', image=br)


# ---------------------------------------------------------------- carte arrondie
class RoundCard(tk.Frame):
    """Conteneur arrondi : placer les widgets enfants dans `.body`."""

    def __init__(self, parent, fill=None, border=None, radius=14, pad=(16, 14), bg=None):
        self._bg = bg or parent.cget('bg')
        super().__init__(parent, bg=self._bg)
        self._fill = fill or T.BG_CARD
        self._border = T.BORDER if border is None else border
        self._radius = T.S(radius)
        self._size = None
        self._job = None
        self._canvas = tk.Canvas(self, bg=self._bg, highlightthickness=0, bd=0)
        self._canvas.place(x=0, y=0, relwidth=1, relheight=1)
        self.body = tk.Frame(self, bg=self._fill)
        self.body.pack(fill='both', expand=True, padx=T.S(pad[0]), pady=T.S(pad[1]))
        self.bind('<Configure>', self._schedule)

    def _schedule(self, _event=None):
        if self._job is None:
            self._job = self.after(10, self._draw)

    def _draw(self, force=False):
        self._job = None
        w, h = self.winfo_width(), self.winfo_height()
        if w < 8 or h < 8 or (not force and (w, h) == self._size):
            return
        self._size = (w, h)
        self._canvas.delete('all')
        _paint_round_rect(self._canvas, w, h, self._radius, self._fill, self._border, 1)

    def set_border(self, color):
        if color != self._border:
            self._border = color
            self._draw(force=True)


# ---------------------------------------------------------------- bouton
class RoundButton(tk.Canvas):
    VARIANTS = {
        'primary': ('#9D4EDD', '#B26AF0', T.TEXT, T.TEXT),
        'secondary': (T.BG_INPUT, T.BORDER, T.TEXT, T.TEXT),
        'ghost': (None, T.BG_HOVER, T.TEXT_MUTED, T.TEXT),
        'danger': ('#2A1422', '#3C1B30', '#FF7B90', '#FFA1B0'),
        'gold': (T.GOLD, T.GOLD_HOVER, '#1A1030', '#1A1030'),
        'nav': (None, T.BG_HOVER, T.TEXT_MUTED, T.TEXT),
    }

    def __init__(self, parent, text, command, variant='secondary', icon=None, anchor='center',
                 height=38, width=None, radius=10, size=10, bold=True):
        self._bgc = parent.cget('bg')
        self._variant = variant
        base, hover, fg, fg_hover = self.VARIANTS[variant]
        self._base, self._hover = base or self._bgc, hover
        self._fg, self._fg_hover = fg, fg_hover
        self._text, self._command, self._icon = text, command, icon
        self._anchor, self._radius = anchor, T.S(radius)
        self._font = (T.FONT, size, 'bold' if bold else 'normal')
        self._enabled, self._active, self._job = True, False, None
        self._color = self._base
        measured = tkfont.Font(family=T.FONT, size=size, weight='bold').measure(text)
        w = width or (measured + T.S(40) + (T.S(30) if icon else 0))
        super().__init__(parent, width=w, height=T.S(height), bg=self._bgc,
                         highlightthickness=0, bd=0, cursor='hand2')
        self.bind('<Configure>', lambda e: self._render())
        self.bind('<Enter>', lambda e: self._fade(self._hover_color()))
        self.bind('<Leave>', lambda e: self._fade(self._rest_color()))
        self.bind('<Button-1>', self._click)

    def _rest_color(self):
        return T.BG_ACTIVE if self._active else self._base

    def _hover_color(self):
        return T.BG_ACTIVE if self._active else self._hover

    def _click(self, _event):
        if self._enabled and self._command:
            self._command()

    def _fade(self, target, steps=5):
        if not self._enabled:
            return
        if self._job:
            self.after_cancel(self._job)
        start = self._color

        def step(i=1):
            if not self.winfo_exists():
                return
            self._color = target if i >= steps else mix(start, target, i / steps)
            self._render()
            self._job = self.after(14, lambda: step(i + 1)) if i < steps else None
        step()

    def _render(self):
        w, h = self.winfo_width(), self.winfo_height()
        if w < 8 or h < 8:
            return
        self.delete('all')
        if self._enabled:
            bg_draw = self._color
            fg = (T.GOLD if self._active else
                  (self._fg_hover if self._color == self._hover else self._fg))
        else:
            bg_draw = self._bgc if self._variant in ('ghost', 'nav') else '#1B1329'
            fg = '#5E5573'

        if bg_draw != self._bgc:
            self.create_image(0, 0, anchor='nw', image=rr_image(w, h, self._radius, bg_draw))
        if self._active:
            self.create_image(T.S(4), (h - T.S(18)) // 2, anchor='nw',
                              image=rr_image(T.S(3), T.S(18), T.S(2), T.GOLD))
        if self._anchor == 'w':
            x = T.S(18)
            if self._icon and T.ICON_FONT:
                self.create_text(x, h // 2, text=self._icon, fill=fg, anchor='w',
                                 font=(T.ICON_FONT, 12))
                x += T.S(32)
            self.create_text(x, h // 2, text=self._text, fill=fg, anchor='w', font=self._font)
        else:
            self.create_text(w // 2, h // 2, text=self._text, fill=fg, font=self._font)

    def set_active(self, active):
        self._active = active
        self._color = self._rest_color()
        self._render()

    def set_enabled(self, enabled):
        if self._job:
            self.after_cancel(self._job)
            self._job = None
        self._enabled = enabled
        self.configure(cursor='hand2' if enabled else 'arrow')
        self._color = self._rest_color()
        self._render()

    def set_text(self, text):
        self._text = text
        self._render()


# Ré-exports des contrôles et mises en page (maintient `import ui_kit as K` unifié)
from ui_controls import (
    Switch, switch_row, make_combo, make_scrollbar, make_entry, make_listbox,
    load_logo, build_header, build_footer, page, card_title,
)
