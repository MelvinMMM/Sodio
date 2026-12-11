"""
Moteur de rendu anti-aliasé pour le HUD flottant Sodio (pilule dynamique).
Pré-calcule les fonds verre sombre avec ombre et halo lumineux, puis anime à 30 FPS :
- Mode Écoute (Rouge #FF3B30) : pastille rouge pulsante + 5 barres d'onde réactives à la voix.
- Mode Transcription (Jaune/Or #FFD700) : pastille dorée + onde lumineuse fluide.
Sortie directe en BGRA prémultiplié pour Win32 UpdateLayeredWindow (zéro crénelage).
"""
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

# Dimensions logiques (96 DPI) : pilule équilibrée + marge pour ombre et halo
PILL_W = 96
PILL_H = 32
MARGIN_X = 16
MARGIN_TOP = 14
MARGIN_BOT = 18

# Palettes d'état (Rouge = écoute, Jaune/Or = transcription)
THEMES = {
    'recording': {
        'body': (15, 10, 26, 238),
        'border': (255, 69, 58, 190),
        'glow': (255, 59, 48, 72),
        'inner_glow': (255, 59, 48, 56),
        'dot': (255, 59, 48, 255),
        'dot_core': (255, 136, 128, 255),
        'dot_halo': (255, 59, 48, 86),
        'bar_base': (255, 64, 56),
        'bar_peak': (255, 182, 176),
    },
    'call': {
        'body': (15, 10, 26, 238),
        'border': (0, 212, 255, 200),
        'glow': (0, 212, 255, 76),
        'inner_glow': (0, 212, 255, 56),
        'dot': (0, 212, 255, 255),
        'dot_core': (165, 244, 255, 255),
        'dot_halo': (0, 212, 255, 90),
        'bar_base': (0, 198, 255),
        'bar_peak': (190, 246, 255),
    },
    'processing': {
        'body': (15, 10, 26, 238),
        'border': (255, 214, 10, 198),
        'glow': (255, 204, 0, 70),
        'inner_glow': (255, 214, 10, 52),
        'dot': (255, 214, 10, 255),
        'dot_core': (255, 242, 158, 255),
        'dot_halo': (255, 214, 10, 88),
        'bar_base': (255, 198, 10),
        'bar_peak': (255, 248, 195),
    },
}

BAR_WEIGHTS = (0.56, 0.88, 1.00, 0.84, 0.54)
BAR_PHASES = (0.0, 0.85, 1.7, 2.55, 3.4)


def _mix_rgb(c1, c2, t):
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


class HudRenderer:
    """Rendu PIL + NumPy haute précision, optimisé par mise en cache des fonds."""

    def __init__(self, scale=1.0):
        self.scale = max(1.0, float(scale))
        self.pw = int(round(PILL_W * self.scale))
        self.ph = int(round(PILL_H * self.scale))
        self.mx = int(round(MARGIN_X * self.scale))
        self.mt = int(round(MARGIN_TOP * self.scale))
        self.mb = int(round(MARGIN_BOT * self.scale))
        self.width = self.pw + self.mx * 2
        self.height = self.ph + self.mt + self.mb
        self._bases = {mode: self._build_base(mode) for mode in THEMES}

    def _build_base(self, mode):
        """Pré-calcule le fond de pilule (ombre portée + halo + verre sombre + bordure)."""
        th = THEMES[mode]
        ss = 2
        cw, ch = self.width * ss, self.height * ss
        x0, y0 = self.mx * ss, self.mt * ss
        x1, y1 = x0 + self.pw * ss - 1, y0 + self.ph * ss - 1
        rad = (self.ph * ss) // 2

        canvas = Image.new('RGBA', (cw, ch), (0, 0, 0, 0))

        # 1. Ombre portée douce (lisible sur fond clair comme sur fond sombre)
        shadow = Image.new('RGBA', (cw, ch), (0, 0, 0, 0))
        dy = int(round(3.0 * self.scale * ss))
        ImageDraw.Draw(shadow).rounded_rectangle(
            (x0, y0 + dy, x1, y1 + dy), radius=rad, fill=(6, 3, 14, 118)
        )
        shadow = shadow.filter(ImageFilter.GaussianBlur(radius=5.5 * self.scale * ss))
        canvas.alpha_composite(shadow)

        # 2. Halo lumineux externe subtil aux couleurs de l'état
        aura = Image.new('RGBA', (cw, ch), (0, 0, 0, 0))
        pad = int(round(0.8 * self.scale * ss))
        ImageDraw.Draw(aura).rounded_rectangle(
            (x0 - pad, y0 - pad, x1 + pad, y1 + pad), radius=rad + pad, fill=th['glow']
        )
        aura = aura.filter(ImageFilter.GaussianBlur(radius=4.2 * self.scale * ss))
        canvas.alpha_composite(aura)

        # 3. Corps verre sombre + lueur interne douce + reflet dégradé supérieur (sans couture)
        body = Image.new('RGBA', (cw, ch), (0, 0, 0, 0))
        ImageDraw.Draw(body).rounded_rectangle((x0, y0, x1, y1), radius=rad, fill=th['body'])

        inner = Image.new('RGBA', (cw, ch), (0, 0, 0, 0))
        gx = x0 + int(round(19 * self.scale * ss))
        gy = (y0 + y1) // 2
        gr = int(round(15 * self.scale * ss))
        ImageDraw.Draw(inner).ellipse((gx - gr, gy - gr, gx + gr, gy + gr), fill=th['inner_glow'])
        inner = inner.filter(ImageFilter.GaussianBlur(radius=6.0 * self.scale * ss))

        # Dégradé verre vertical subtil sur le tiers supérieur (zéro ligne médiane)
        grad_h = max(2, int((y1 - y0) * 0.45))
        sheen = Image.new('RGBA', (cw, ch), (0, 0, 0, 0))
        s_draw = ImageDraw.Draw(sheen)
        for row in range(grad_h):
            t = 1.0 - (row / grad_h)
            a = int(20 * (t ** 2.2))
            if a > 0:
                s_draw.line((x0, y0 + row, x1, y0 + row), fill=(255, 255, 255, a))

        mask = Image.new('L', (cw, ch), 0)
        ImageDraw.Draw(mask).rounded_rectangle((x0, y0, x1, y1), radius=rad, fill=255)
        lit = Image.alpha_composite(Image.alpha_composite(body, inner), sheen)
        body.paste(lit, (0, 0), mask)
        canvas.alpha_composite(body)

        # 4. Bordure lumineuse fine et parfaitement anti-aliasée
        bw = max(2, int(round(1.25 * self.scale * ss)))
        border = Image.new('RGBA', (cw, ch), (0, 0, 0, 0))
        ImageDraw.Draw(border).rounded_rectangle(
            (x0, y0, x1, y1), radius=rad, outline=th['border'], width=bw
        )
        canvas.alpha_composite(border)

        return canvas.resize((self.width, self.height), Image.LANCZOS)

    def render_image(self, mode, phase, level=0.0):
        """Génère une frame RGBA complète pour l'état ('recording' ou 'processing')."""
        th = THEMES.get(mode, THEMES['recording'])
        base = self._bases.get(mode, self._bases['recording']).copy()

        ss = 2
        iw, ih = self.pw * ss, self.ph * ss
        overlay = Image.new('RGBA', (iw, ih), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay, 'RGBA')
        cy = ih / 2.0

        # 1. Pastille lumineuse gauche + halo respirant concentrique
        is_live = mode in ('recording', 'call')
        dx = 19.0 * self.scale * ss
        pulse = 0.5 + 0.5 * math.sin(phase * (3.4 if is_live else 4.8))
        halo_r = (6.4 + 2.4 * pulse + (1.6 * level if is_live else 0.0)) * self.scale * ss
        halo_a = int(th['dot_halo'][3] * (0.42 + 0.58 * pulse))
        draw.ellipse(
            (dx - halo_r, cy - halo_r, dx + halo_r, cy + halo_r),
            fill=(*th['dot_halo'][:3], halo_a),
        )

        dot_r = (4.5 + 0.38 * pulse) * self.scale * ss
        draw.ellipse((dx - dot_r, cy - dot_r, dx + dot_r, cy + dot_r), fill=th['dot'])

        core_r = dot_r * 0.44
        draw.ellipse(
            (dx - core_r * 1.25, cy - core_r * 1.25, dx + core_r * 0.75, cy + core_r * 0.75),
            fill=th['dot_core'],
        )

        # 2. 5 barres d'onde centrées symétriquement (marge droite = ~17px)
        bar_w = 3.2 * self.scale * ss
        bar_gap = 6.2 * self.scale * ss
        start_x = 38.5 * self.scale * ss
        min_h = 3.8 * self.scale * ss
        max_h = 15.5 * self.scale * ss

        for i in range(5):
            bx = start_x + i * (bar_w + bar_gap)
            if is_live:
                idle = 0.12 + 0.10 * math.sin(phase * 3.2 + BAR_PHASES[i])
                ripple = 0.78 + 0.22 * math.sin(phase * 8.6 + i * 1.15)
                amp = min(1.0, max(idle, level * BAR_WEIGHTS[i] * ripple + idle * 0.35))
            else:
                wave = 0.5 + 0.5 * math.sin(phase * 6.0 - i * 0.85)
                amp = 0.16 + 0.70 * (wave ** 1.65)

            bh = min_h + (max_h - min_h) * amp
            y_top = cy - bh / 2.0
            y_bot = cy + bh / 2.0
            rgb = _mix_rgb(th['bar_base'], th['bar_peak'], min(1.0, (amp ** 1.3) * 0.75))
            alpha = int(205 + 50 * amp)
            draw.rounded_rectangle(
                (bx, y_top, bx + bar_w, y_bot),
                radius=bar_w / 2.0,
                fill=(*rgb, alpha),
            )

        overlay_small = overlay.resize((self.pw, self.ph), Image.BILINEAR)
        base.alpha_composite(overlay_small, (self.mx, self.mt))
        return base

    def render_bgra_bytes(self, mode, phase, level=0.0):
        """Retourne les octets BGRA prémultipliés (prêts pour Win32 UpdateLayeredWindow)."""
        img = self.render_image(mode, phase, level)
        arr = np.asarray(img, dtype=np.uint16)
        alpha = arr[:, :, 3:4]
        pre_rgb = (arr[:, :, :3] * alpha + 127) // 255
        out = np.empty((self.height, self.width, 4), dtype=np.uint8)
        out[:, :, 0] = pre_rgb[:, :, 2]  # B
        out[:, :, 1] = pre_rgb[:, :, 1]  # G
        out[:, :, 2] = pre_rgb[:, :, 0]  # R
        out[:, :, 3] = arr[:, :, 3]      # A
        return out.tobytes()
