import pygame, math, time, sys, os

W, H = 1920, 1080
BEYAZ   = (255, 255, 255)
SIYAH   = (0, 0, 0)
KIRMIZI = (220, 50,  50)
YESIL   = (50,  200, 100)
MAVI    = (100, 180, 255)
GRI     = (50,  55,  65)
KOYU    = (10,  12,  20)

_ASSET_DIR  = os.path.join(os.path.dirname(__file__), "assets")
_FONT_CACHE = {}

def _font_path(bold=False):
    name = "Rajdhani-Bold.ttf" if bold else "Rajdhani-Regular.ttf"
    return os.path.join(_ASSET_DIR, name)

def get_font(size, bold=False):
    key = (size, bold)
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    path = _font_path(bold)
    if os.path.exists(path):
        f = pygame.font.Font(path, size)
    else:
        fallbacks = ["Segoe UI", "Arial", "Tahoma", "Calibri"]
        f = None
        for name in fallbacks:
            try:
                f = pygame.font.SysFont(name, size, bold=bold)
                break
            except Exception:
                pass
        if f is None:
            f = pygame.font.SysFont(None, size, bold=bold)
    _FONT_CACHE[key] = f
    return f


def word_wrap(font, text, max_width):
    words = text.split()
    lines, cur = [], []
    for word in words:
        test = " ".join(cur + [word])
        if font.size(test)[0] <= max_width:
            cur.append(word)
        else:
            if cur:
                lines.append(" ".join(cur))
            cur = [word]
    if cur:
        lines.append(" ".join(cur))
    return lines


def blit_center(surf, text, font, color, cx, cy):
    s = font.render(text, True, color)
    surf.blit(s, s.get_rect(center=(cx, cy)))


def draw_crosshair(surf, x, y, color=(220, 60, 60), size=27):
    x, y = int(x), int(y)
    pygame.draw.line(surf, color, (x - size, y), (x + size, y), 2)
    pygame.draw.line(surf, color, (x, y - size), (x, y + size), 2)
    pygame.draw.circle(surf, color, (x, y), 14, 2)


def dwell_ring(surf, cx, cy, progress, radius=42, color=(100, 220, 180)):
    if progress <= 0:
        return
    pygame.draw.circle(surf, (35, 38, 50), (cx, cy), radius, 2)
    if progress > 0.01:
        end  = -math.pi / 2 + progress * 2 * math.pi
        rect = (cx - radius, cy - radius, radius * 2, radius * 2)
        pygame.draw.arc(surf, color, rect, -math.pi / 2, end, 4)


def fade_to_black(screen, clock, duration=1.0):
    snap  = screen.copy()
    steps = max(1, int(duration * 60))
    for i in range(steps + 1):
        a  = int(255 * i / steps)
        screen.blit(snap, (0, 0))
        ov = pygame.Surface((W, H))
        ov.fill(SIYAH)
        ov.set_alpha(a)
        screen.blit(ov, (0, 0))
        pygame.display.flip()
        clock.tick(60)
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                pygame.quit(); sys.exit()


def fade_from_black(screen, draw_fn, clock, duration=0.8):
    steps = max(1, int(duration * 60))
    for i in range(steps + 1):
        a = int(255 * (1 - i / steps))
        draw_fn(screen)
        ov = pygame.Surface((W, H))
        ov.fill(SIYAH)
        ov.set_alpha(a)
        screen.blit(ov, (0, 0))
        pygame.display.flip()
        clock.tick(60)
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                pygame.quit(); sys.exit()


def show_chapter_intro(screen, clock, number, title, location, lines,
                       hold=3.5, fade_in=1.0, fade_out=0.8):
    """Display a full-screen story card between chapters."""
    num_f   = get_font(96, bold=True)
    tit_f   = get_font(54, bold=True)
    loc_f   = get_font(30)
    body_f  = get_font(32)

    def _render(alpha):
        screen.fill((4, 5, 10))
        # Decorative horizontal rule
        pygame.draw.line(screen, (30, 40, 60), (W//2 - 360, H//2 - 140), (W//2 + 360, H//2 - 140), 1)
        pygame.draw.line(screen, (30, 40, 60), (W//2 - 360, H//2 + 120), (W//2 + 360, H//2 + 120), 1)

        def blit_a(surf, cx, cy):
            surf.set_alpha(alpha)
            screen.blit(surf, surf.get_rect(center=(cx, cy)))

        ns = num_f.render(number, True, (40, 60, 100))
        blit_a(ns, W//2, H//2 - 190)

        ts = tit_f.render(title, True, (160, 200, 255))
        blit_a(ts, W//2, H//2 - 110)

        ls = loc_f.render(location, True, (55, 75, 105))
        blit_a(ls, W//2, H//2 - 55)

        y = H//2 - 5
        for ln in lines:
            bs = body_f.render(ln, True, (130, 150, 180))
            blit_a(bs, W//2, y)
            y += 44

    def _play(dur, alpha_fn):
        steps = max(1, int(dur * 60))
        for i in range(steps + 1):
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    pygame.quit(); sys.exit()
                if ev.type == pygame.KEYDOWN:
                    return
            _render(alpha_fn(i / steps))
            pygame.display.flip()
            clock.tick(60)

    _play(fade_in,  lambda t: int(255 * t))
    _play(hold,     lambda t: 255)
    _play(fade_out, lambda t: int(255 * (1 - t)))


def show_round_instructions(screen, clock, title, lines, duration=5.0):
    """Round başlamadan önce 5 saniye büyük yazılarla talimat göster."""
    title_f = get_font(80, bold=True)
    line_f  = get_font(48)
    hint_f  = get_font(26)

    t = 0.0
    while t < duration:
        dt = clock.tick(60) / 1000.0
        t += dt
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                pygame.quit(); sys.exit()
            if ev.type == pygame.KEYDOWN and ev.key == pygame.K_SPACE:
                return

        if t < 0.6:
            alpha = int(255 * t / 0.6)
        elif t > duration - 0.5:
            alpha = int(255 * (duration - t) / 0.5)
        else:
            alpha = 255

        screen.fill((4, 5, 10))

        # Başlık
        ts = title_f.render(title, True, (80, 140, 230))
        ts.set_alpha(alpha)
        screen.blit(ts, ts.get_rect(centerx=W // 2, centery=H // 2 - 120 - len(lines) * 28))

        # Çizgi
        pygame.draw.line(screen, (25, 40, 70),
                         (W // 2 - 420, H // 2 - 60 - len(lines) * 28),
                         (W // 2 + 420, H // 2 - 60 - len(lines) * 28), 1)

        # Talimat satırları
        y = H // 2 - 40 - len(lines) * 28
        for ln in lines:
            s = line_f.render(ln, True, (180, 205, 240))
            s.set_alpha(alpha)
            screen.blit(s, s.get_rect(centerx=W // 2, top=y))
            y += 62

        # Geri sayım
        remain = max(0.0, duration - t)
        prog   = 1.0 - remain / duration
        bar_w  = 500
        bar_x  = W // 2 - bar_w // 2
        bar_y  = H - 80
        pygame.draw.rect(screen, (20, 28, 45), (bar_x, bar_y, bar_w, 10), border_radius=5)
        pygame.draw.rect(screen, (60, 110, 200), (bar_x, bar_y, int(bar_w * prog), 10), border_radius=5)
        hs = hint_f.render(f"{remain:.1f}s  —  Space = atla", True, (35, 48, 72))
        screen.blit(hs, hs.get_rect(centerx=W // 2, top=bar_y + 18))

        pygame.display.flip()


class SubtitleBar:
    def __init__(self, size=52):
        self._queue      = []
        self._text       = ""
        self._show_until = 0.0
        self._alpha      = 0.0
        self.font        = get_font(size)

    def say(self, text, duration=None):
        if duration is None:
            duration = max(2.0, len(text) * 0.055)
        self._queue.append((text, duration))

    def update(self, dt):
        now = time.time()
        if now >= self._show_until and self._queue:
            self._text, dur  = self._queue.pop(0)
            self._show_until = now + dur
        self._alpha = min(255.0, self._alpha + 600 * dt) if self._text and now < self._show_until \
                      else max(0.0, self._alpha - 400 * dt)

    def draw(self, surf):
        if self._alpha < 5 or not self._text:
            return
        bar = pygame.Surface((W, 108), pygame.SRCALPHA)
        bar.fill((0, 0, 0, int(self._alpha * 0.80)))
        surf.blit(bar, (0, H - 118))
        s = self.font.render(self._text, True, BEYAZ)
        s.set_alpha(int(self._alpha))
        surf.blit(s, s.get_rect(center=(W // 2, H - 64)))

    def clear(self):
        self._queue.clear()
        self._text       = ""
        self._show_until = 0.0
        self._alpha      = 0.0

    def is_empty(self):
        return not self._queue and time.time() >= self._show_until


class DialogueChoices:
    """Choices can be plain strings or (label, hint) tuples."""
    def __init__(self, choices, dwell=3.0):
        self.choices  = choices
        self.dwell    = dwell
        self.dwells   = [0.0] * len(choices)
        self.selected = None
        self.font     = get_font(28, bold=True)
        self.hint_f   = get_font(22)
        self._build_rects()

    def _label(self, i):
        c = self.choices[i]
        return c[0] if isinstance(c, tuple) else c

    def _hint(self, i):
        c = self.choices[i]
        return c[1] if isinstance(c, tuple) else None

    def _build_rects(self):
        n     = len(self.choices)
        w     = min(510, (W - 90) // n - 22)
        h     = 120
        gap   = 21
        total = n * w + (n - 1) * gap
        x0    = W // 2 - total // 2
        y     = H - 225
        self.rects = [pygame.Rect(x0 + i * (w + gap), y, w, h) for i in range(n)]

    def click(self, x, y):
        """Instant selection via mouse click. Returns index or None."""
        if self.selected is not None:
            return None
        for i, rect in enumerate(self.rects):
            if rect.collidepoint(x, y):
                self.selected = i
                return i
        return None

    def select(self, i):
        """Instant selection via keyboard or external trigger."""
        if self.selected is None and 0 <= i < len(self.choices):
            self.selected = i
        return self.selected

    def update(self, aktif, gx, gy, dt):
        if self.selected is not None:
            return self.selected
        for i, rect in enumerate(self.rects):
            gazing = aktif and rect.collidepoint(int(gx), int(gy))
            if gazing:
                self.dwells[i] = min(self.dwell, self.dwells[i] + dt)
            else:
                self.dwells[i] = max(0.0, self.dwells[i] - dt * 1.8)
            if self.dwells[i] >= self.dwell:
                self.selected = i
                return i
        return None

    def draw(self, surf):
        if self.selected is not None:
            return
        _KEY_HINTS = ["E", "H", "3", "4"]
        for i, rect in enumerate(self.rects):
            prog  = self.dwells[i] / self.dwell
            label = self._label(i)
            hint  = self._hint(i)
            bg    = (22, 36, 54) if prog > 0 else (14, 16, 24)
            pygame.draw.rect(surf, bg, rect, border_radius=8)
            brd = (80, 120, 200) if prog > 0.05 else (48, 58, 78)
            pygame.draw.rect(surf, brd, rect, 2, border_radius=8)

            text_y = rect.centery - (14 if hint else 0)
            ls = word_wrap(self.font, label, rect.w - 24)
            ty = text_y - (len(ls) * 32) // 2
            for ln in ls:
                s = self.font.render(ln, True, BEYAZ)
                surf.blit(s, s.get_rect(centerx=rect.centerx, top=ty))
                ty += 33

            if hint:
                hs = self.hint_f.render(hint, True, (90, 110, 140))
                surf.blit(hs, hs.get_rect(centerx=rect.centerx, top=text_y + 22))

            # Keyboard shortcut label (top-left corner of button)
            if i < len(_KEY_HINTS):
                kf = get_font(18)
                ks = kf.render(_KEY_HINTS[i], True, (55, 80, 130) if prog < 0.05 else (100, 150, 230))
                surf.blit(ks, (rect.x + 8, rect.y + 6))

            if prog > 0:
                bar_w = int((rect.w - 6) * prog)
                pygame.draw.rect(surf, MAVI, (rect.x + 3, rect.bottom - 7, bar_w, 4))
