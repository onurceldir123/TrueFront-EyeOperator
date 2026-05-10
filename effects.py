"""Görsel efektler: namlu flaşı, isabet patlaması, ekran flaşı, mermi."""
import pygame, math, random


class _Tracer:
    """Hızlı mermi izi: başlangıç noktasından hedefe doğru."""
    def __init__(self, x, y, tx, ty):
        dx, dy = tx - x, ty - y
        d = math.hypot(dx, dy) or 1
        self.x, self.y = float(x), float(y)
        speed = 1600.0
        self.vx = (dx / d) * speed
        self.vy = (dy / d) * speed
        self.t  = 0.0
        self.life = d / speed

    @property
    def alive(self): return self.t < self.life

    def update(self, dt):
        self.t += dt
        self.x += self.vx * dt
        self.y += self.vy * dt

    def draw(self, surf):
        x, y = int(self.x), int(self.y)
        tx = int(self.x - self.vx * 0.03)
        ty = int(self.y - self.vy * 0.03)
        pygame.draw.line(surf, (220, 170, 60), (tx, ty), (x, y), 2)
        pygame.draw.circle(surf, (255, 245, 180), (x, y), 3)


class _MuzzleFlash:
    def __init__(self, x, y):
        self.x, self.y = x, y
        self.t, self.dur = 0.0, 0.10

    @property
    def alive(self): return self.t < self.dur

    def update(self, dt): self.t += dt

    def draw(self, surf):
        p = 1 - self.t / self.dur
        r = int(38 * p)
        if r > 1:
            s = pygame.Surface((r*2+2, r*2+2), pygame.SRCALPHA)
            pygame.draw.circle(s, (255, 220, 80, int(180 * p)), (r+1, r+1), r)
            surf.blit(s, (int(self.x)-r-1, int(self.y)-r-1))
        rc = max(1, int(16 * p))
        pygame.draw.circle(surf, (255, 255, 220), (int(self.x), int(self.y)), rc)
        for i in range(4):
            a = math.pi / 2 * i
            lx = int(self.x + math.cos(a) * 32 * p)
            ly = int(self.y + math.sin(a) * 32 * p)
            pygame.draw.line(surf, (255, 200, 60), (int(self.x), int(self.y)), (lx, ly), 2)


class _Particle:
    def __init__(self, x, y, color):
        a = random.uniform(0, math.pi * 2)
        s = random.uniform(90, 300)
        self.x, self.y = float(x), float(y)
        self.vx, self.vy = math.cos(a) * s, math.sin(a) * s
        self.life = random.uniform(0.18, 0.48)
        self.t, self.r, self.color = 0.0, random.randint(3, 9), color

    @property
    def alive(self): return self.t < self.life

    def update(self, dt):
        self.t += dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vy += 140 * dt

    def draw(self, surf):
        p = 1 - self.t / self.life
        r = max(1, int(self.r * p))
        s = pygame.Surface((r*2+2, r*2+2), pygame.SRCALPHA)
        pygame.draw.circle(s, (*self.color, int(230 * p)), (r+1, r+1), r)
        surf.blit(s, (int(self.x)-r-1, int(self.y)-r-1))


class _HitEffect:
    def __init__(self, x, y, color=(255, 80, 30), n=16):
        self.x, self.y, self.color = x, y, color
        self.particles = [_Particle(x, y, color) for _ in range(n)]
        self.ring_t, self.ring_dur = 0.0, 0.24

    @property
    def alive(self):
        return self.ring_t < self.ring_dur or any(p.alive for p in self.particles)

    def update(self, dt):
        self.ring_t += dt
        for p in self.particles: p.update(dt)

    def draw(self, surf):
        if self.ring_t < self.ring_dur:
            p = self.ring_t / self.ring_dur
            r = int(55 * p)
            s = pygame.Surface((r*2+4, r*2+4), pygame.SRCALPHA)
            pygame.draw.circle(s, (*self.color, int(200 * (1-p))), (r+2, r+2), r, 4)
            surf.blit(s, (int(self.x)-r-2, int(self.y)-r-2))
        for p in self.particles:
            if p.alive: p.draw(surf)


class _ScreenFlash:
    def __init__(self, color, dur, max_alpha):
        self.color, self.dur, self.max_alpha = color, dur, max_alpha
        self.t = 0.0

    @property
    def alive(self): return self.t < self.dur

    def update(self, dt): self.t += dt

    def draw(self, surf, W, H):
        p = max(0.0, 1 - self.t / self.dur)
        ov = pygame.Surface((W, H), pygame.SRCALPHA)
        ov.fill((*self.color, int(self.max_alpha * p)))
        surf.blit(ov, (0, 0))


class EffectManager:
    def __init__(self, W=1920, H=1080):
        self._efx = []
        self.W, self.H = W, H

    def muzzle(self, x, y):
        self._efx.append(_MuzzleFlash(x, y))

    def tracer(self, x, y, tx, ty):
        self._efx.append(_Tracer(x, y, tx, ty))

    def hit(self, x, y, color=(255, 80, 30)):
        self._efx.append(_HitEffect(x, y, color=color))

    def flash(self, color=(220, 40, 40), dur=0.22, alpha=110):
        self._efx.append(_ScreenFlash(color, dur, alpha))

    def update(self, dt):
        for e in self._efx: e.update(dt)
        self._efx = [e for e in self._efx if e.alive]

    def draw(self, surf):
        for e in self._efx:
            if isinstance(e, _ScreenFlash):
                e.draw(surf, self.W, self.H)
            else:
                e.draw(surf)
