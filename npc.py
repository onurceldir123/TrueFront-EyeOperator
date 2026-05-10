import pygame, math

BEYAZ = (255, 255, 255)
IRIS  = (100, 180, 255)
GRI   = (50, 50, 60)

IFADE = {
    "sleepy":     dict(eye_open=0.08, squint=0.0, brow_h=-0.1, smile= 0.0, mouth_o=0.0, eye_r=0.9),
    "curious":    dict(eye_open=1.0,  squint=0.0, brow_h= 0.8, smile= 0.0, mouth_o=0.0, eye_r=1.2),
    "happy":      dict(eye_open=0.5,  squint=1.0, brow_h= 0.2, smile= 1.0, mouth_o=0.0, eye_r=1.0),
    "surprised":  dict(eye_open=1.0,  squint=0.0, brow_h= 1.0, smile= 0.0, mouth_o=1.0, eye_r=1.4),
    "sad":        dict(eye_open=0.85, squint=0.0, brow_h=-0.8, smile=-1.0, mouth_o=0.0, eye_r=0.9),
    # Extra emotions
    "melancholy": dict(eye_open=0.55, squint=0.0, brow_h=-0.4, smile=-0.5, mouth_o=0.0, eye_r=0.85),
    "worried":    dict(eye_open=0.95, squint=0.0, brow_h= 0.5, smile=-0.3, mouth_o=0.0, eye_r=1.05),
    "pensive":    dict(eye_open=0.65, squint=0.0, brow_h= 0.1, smile= 0.0, mouth_o=0.0, eye_r=0.90),
}

def lerp(a, b, t): return a + (b - a) * t
def lerpd(a, b, t): return {k: lerp(a[k], b[k], t) for k in a}

def _goz(surf, cx, cy, br, p, pox, poy):
    r = int(br * p["eye_r"])
    eo = p["eye_open"]
    if eo < 0.15:
        pygame.draw.line(surf, BEYAZ, (cx - r, cy), (cx + r, cy), 6)
        return
    if p["squint"] > 0.5:
        pygame.draw.arc(surf, BEYAZ, (cx-r, cy-r//2, r*2, r), 0, math.pi, 8)
        return
    yh = max(6, int(r * eo))
    pygame.draw.ellipse(surf, BEYAZ, (cx-r, cy-yh, r*2, yh*2))
    ir = max(6, int(r * 0.52 * eo))
    px = cx + int(pox * r * 0.28)
    py = cy + int(poy * yh * 0.28)
    pygame.draw.circle(surf, IRIS,          (px, py), ir)
    pygame.draw.circle(surf, (10, 10, 30),  (px, py), max(3, ir // 2))
    pygame.draw.circle(surf, BEYAZ,         (px - ir//3, py - ir//3), max(2, ir//5))

def _kas(surf, cx, cy, br, bh, sol):
    ky = cy - int(br * 0.82) - int(bh * 18)
    eg = int(bh * 12)
    kw = int(br * 0.6)
    p1 = (cx-kw, ky+eg) if sol else (cx-kw, ky-eg)
    p2 = (cx+kw, ky-eg) if sol else (cx+kw, ky+eg)
    pygame.draw.line(surf, BEYAZ, p1, p2, 7)

def _agiz(surf, cx, cy, r, smile, mo):
    ay = cy + int(r * 0.52)
    aw = int(r * 0.52)
    if mo > 0.5:
        or_ = int(r * 0.18)
        pygame.draw.circle(surf, GRI,   (cx, ay), or_)
        pygame.draw.circle(surf, BEYAZ, (cx, ay), or_, 4)
        return
    ah   = max(3, int(abs(smile) * r * 0.22))
    rect = (cx - aw, ay - ah, aw * 2, ah * 2)
    if   smile >  0.1: pygame.draw.arc(surf, BEYAZ, rect, math.pi,  2*math.pi, 6)
    elif smile < -0.1: pygame.draw.arc(surf, BEYAZ, rect, 0,         math.pi,  6)
    else:              pygame.draw.line(surf, BEYAZ, (cx-aw, ay), (cx+aw, ay), 6)

def draw_face(surf, cx, cy, r, params, pox=0.0, poy=0.0):
    br = int(r * 0.28)
    gd = int(r * 0.44)
    ey = cy - int(r * 0.08)
    pygame.draw.circle(surf, (18, 18, 28), (cx, cy), r)
    for dx, sol in [(-gd, True), (gd, False)]:
        _goz(surf, cx+dx, ey, br, params, pox, poy)
        _kas(surf, cx+dx, ey, br, params["brow_h"], sol)
    _agiz(surf, cx, cy, r, params["smile"], params["mouth_o"])


class NPC:
    def __init__(self, cx, cy, radius=270, start="curious"):
        self.cx = cx
        self.cy = cy
        self.r  = radius
        self.cur_p = dict(IFADE[start])
        self.hedef = start
        self.gt    = 1.0
        self.pox   = 0.0
        self.poy   = 0.0
        self.gecis = 0.8

    def set_expression(self, name):
        if name in IFADE and name != self.hedef:
            self.hedef = name
            self.gt    = 0.0

    def update(self, dt, gx=None, gy=None, W=1920, H=1080):
        self.gt    = min(1.0, self.gt + dt / self.gecis)
        self.cur_p = lerpd(self.cur_p, IFADE[self.hedef], self.gt)
        if gx is not None:
            tx = max(-1.0, min(1.0, (gx - self.cx) / (W / 2)))
            ty = max(-1.0, min(1.0, (gy - self.cy) / (H / 2)))
            self.pox = lerp(self.pox, tx, min(1.0, dt * 6))
            self.poy = lerp(self.poy, ty, min(1.0, dt * 6))

    def draw(self, surf):
        draw_face(surf, self.cx, self.cy, self.r, self.cur_p, self.pox, self.poy)

    def is_gazed(self, gx, gy):
        return math.hypot(gx - self.cx, gy - self.cy) < self.r * 1.1
