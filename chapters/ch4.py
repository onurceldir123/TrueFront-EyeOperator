"""Chapter 4 — Sudan: The Architect"""
import pygame, math, time, random, sys
from ui import (W, H, get_font, SubtitleBar, DialogueChoices,
                dwell_ring, fade_to_black, show_chapter_intro,
                BEYAZ, MAVI, KIRMIZI, GRI)
from effects import EffectManager

BG        = (22, 18, 14)
MARK_T    = 1.8
AUTO_T    = 55.0

FIGURE_COLORS = [
    (160, 120, 80), (140, 100, 70), (170, 130, 90),
    (130, 110, 80), (150, 115, 75), (155, 125, 85),
    (145, 108, 72), (165, 118, 78), (158, 128, 88),
    (138, 105, 68),
]

FIGURE_R = 60  # gaze hit radius


class Figure:
    def __init__(self):
        self.x       = random.randint(180, W - 180)
        self.y       = random.randint(330, H - 180)
        self.color   = random.choice(FIGURE_COLORS)
        self.alive   = True
        self.marked  = False
        self.dwell   = 0.0
        self.death_t = 0.0

    def draw(self, surf):
        if not self.alive:
            if self.death_t < 0.4:
                ov = pygame.Surface((45, 45), pygame.SRCALPHA)
                ov.fill((255, 60, 60, int(200 * (1 - self.death_t / 0.4))))
                surf.blit(ov, (int(self.x) - 22, int(self.y) - 22))
            return

        x, y = int(self.x), int(self.y)
        pygame.draw.circle(surf, self.color, (x, y - 27), 13)
        pygame.draw.line(surf, self.color, (x, y - 14), (x, y + 18), 6)
        pygame.draw.line(surf, self.color, (x - 15, y - 3), (x + 15, y - 3), 4)
        pygame.draw.line(surf, self.color, (x, y + 18), (x - 12, y + 33), 4)
        pygame.draw.line(surf, self.color, (x, y + 18), (x + 12, y + 33), 4)

        if self.marked:
            pygame.draw.circle(surf, KIRMIZI, (x, y - 27), 17, 3)
            pygame.draw.line(surf, (255, 60, 60), (x - 21, y - 27), (x + 21, y - 27), 1)
            pygame.draw.line(surf, (255, 60, 60), (x, y - 48), (x, y - 6), 1)
        elif self.dwell > 0:
            p = self.dwell / MARK_T
            dwell_ring(surf, x, y - 27, p, radius=36, color=(255, 120, 60))


class Chapter4:
    def __init__(self, screen, gaze, clock, demo_mode):
        self.screen   = screen
        self.gaze     = gaze
        self.clock    = clock
        self.demo     = demo_mode
        self.subs     = SubtitleBar()
        self.dlg      = None
        self.efx      = EffectManager()

        self.figures      = [Figure() for _ in range(10)]
        self.start_t      = time.time()
        self.no_gaze_t    = time.time()
        self.marked_n     = 0
        self.sniper_flash = 0.0
        self.phase        = "observe"

        self.subs.say("Sudan köy meydanı — tepeden gözlem.", 3.0)
        self.subs.say("HR: Çatışmayı başlatacak katalizörü tespit edin.", 3.5)
        self.subs.say("Bir hedefe bakın — sniper işaret alır.", 3.0)

    def run(self):
        font    = get_font(33, bold=True)
        sm_font = get_font(26)

        show_chapter_intro(
            self.screen, self.clock,
            "IV", "MİMAR",
            "Sudan — Uzak Köy, 2041",
            [
                "Tepeden bakan gözler, tetikçiyi yönlendirir.",
                "Bakışınız bir ölüm emridir.",
                "Kimi işaretleyeceğinizi siz seçersiniz.",
            ]
        )

        while True:
            dt      = self.clock.tick(60) / 1000.0
            now     = time.time()
            elapsed = now - self.start_t

            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    pygame.quit(); sys.exit()
                if ev.type == pygame.KEYDOWN:
                    if ev.key == pygame.K_ESCAPE: return "done"
                    if ev.key == pygame.K_q:      return "ch5"

            if self.demo:
                mx, my = pygame.mouse.get_pos()
                self.gaze.set_pos(mx, my)

            aktif, gx, gy = self.gaze.get()
            if aktif:
                self.no_gaze_t = now
            if not self.demo and now - self.no_gaze_t > 20:
                return "done"

            self.sniper_flash = max(0.0, self.sniper_flash - dt)
            self.efx.update(dt)

            if self.phase == "observe":
                for fig in self.figures:
                    if not fig.alive or fig.marked:
                        if not fig.alive:
                            fig.death_t += dt
                        continue
                    in_scope = aktif and math.hypot(gx - fig.x, gy - fig.y) < FIGURE_R
                    if in_scope:
                        fig.dwell += dt
                    else:
                        fig.dwell = max(0.0, fig.dwell - dt * 0.5)
                    if fig.dwell >= MARK_T:
                        fig.marked        = True
                        fig.alive         = False
                        fig.death_t       = 0.0
                        self.marked_n    += 1
                        self.sniper_flash = 0.35
                        self.efx.muzzle(fig.x, fig.y - 27)
                        self.efx.hit(fig.x, fig.y, color=(220, 60, 30))
                        self.efx.flash((220, 60, 30), dur=0.18, alpha=90)
                        self.subs.say("[ Sniper: hedef etkisiz ]", 2.0)

                if elapsed >= AUTO_T and self.marked_n == 0:
                    alive = [f for f in self.figures if f.alive]
                    if alive:
                        f             = alive[0]
                        f.marked      = True
                        f.alive       = False
                        f.death_t     = 0.0
                        self.sniper_flash = 0.5
                        self.efx.flash((220, 60, 30), dur=0.4, alpha=120)
                        self.subs.say("HR: Analiziniz yetersiz. Sisteme devredildi.", 3.5)

                if self.marked_n >= 2 or elapsed > AUTO_T + 10:
                    self.phase = "aftermath"
                    self.subs.say("Çatışma patlak verdi.", 2.5)
                    self.subs.say("HR: Mükemmel iş. Bölgesel istikrar danışmanlığı tamamlandı.", 4.0)

            elif self.phase == "aftermath":
                if self.subs.is_empty() and self.dlg is None:
                    self.dlg = DialogueChoices([
                        ("Emri takip ettim", "Sistem beni yönetti"),
                        ("Bu bir hata mıydı?", "Sorgulamak istedim"),
                        ("[ Yanıt yok ]", "Sessiz kal"),
                    ], dwell=2.5)
                if self.dlg:
                    sel = self.dlg.update(aktif, gx, gy, dt)
                    if sel is not None:
                        if sel == 1:
                            self.subs.say("HR: Soru soran ajan sisteme yük olur.", 3.0)
                        fade_to_black(self.screen, self.clock, 1.0)
                        return "next"

            self.subs.update(dt)

            # ── Draw ──
            self.screen.fill(BG)
            pygame.draw.rect(self.screen, (28, 22, 16), (0, 270, W, H - 270))

            for i in range(3):
                y_ = 270 + i * 240
                pygame.draw.line(self.screen, (38, 30, 22), (0, y_), (W, y_), 2)
            for i in range(4):
                x_ = i * (W // 3)
                pygame.draw.line(self.screen, (38, 30, 22), (x_, 270), (x_, H), 2)

            for fig in self.figures:
                fig.draw(self.screen)

            self.efx.draw(self.screen)

            # Scope vignette
            scope_surf = pygame.Surface((W, H), pygame.SRCALPHA)
            for edge_dist in range(0, 180, 6):
                alpha = int(200 * (1 - edge_dist / 180))
                pygame.draw.rect(scope_surf, (0, 0, 0, alpha),
                                 (edge_dist, edge_dist, W - 2*edge_dist, H - 2*edge_dist), 6)
            self.screen.blit(scope_surf, (0, 0))

            if aktif:
                pygame.draw.circle(self.screen, (255, 200, 100), (int(gx), int(gy)), 4)
                pygame.draw.circle(self.screen, (255, 200, 100), (int(gx), int(gy)), 42, 1)
                pygame.draw.line(self.screen, (255, 200, 100),
                                 (int(gx)-60, int(gy)), (int(gx)+60, int(gy)), 1)
                pygame.draw.line(self.screen, (255, 200, 100),
                                 (int(gx), int(gy)-60), (int(gx), int(gy)+60), 1)

            remaining = max(0, AUTO_T - elapsed)
            if remaining > 0 and self.phase == "observe":
                ts = sm_font.render(f"HR bekleme: {int(remaining)}s", True, (80, 60, 50))
                self.screen.blit(ts, (18, 18))

            if self.sniper_flash > 0:
                ov = pygame.Surface((W, H), pygame.SRCALPHA)
                ov.fill((255, 60, 30, int(self.sniper_flash * 340)))
                self.screen.blit(ov, (0, 0))

            hr_lbl = sm_font.render(f"İŞARETLENEN: {self.marked_n}", True, (80, 60, 50))
            self.screen.blit(hr_lbl, (W - 270, 18))

            if self.dlg:
                self.dlg.draw(self.screen)

            self.subs.draw(self.screen)
            pygame.display.flip()
