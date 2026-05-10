"""Chapter 5 — The Machine Mirror"""
import pygame, math, time, random, sys
from npc import NPC, IFADE, lerpd, lerp
from ui import (W, H, get_font, SubtitleBar, DialogueChoices,
                dwell_ring, fade_to_black, show_chapter_intro,
                BEYAZ, MAVI, KIRMIZI, KOYU)
from effects import EffectManager

BG     = (8, 8, 14)
SCAN_T = 1.2
FIRE_T = 3.5

FIGURES = [
    ("robot",   "Ajan #4-A",  "sleepy"),
    ("human",   "Ajan Kaya",  "curious"),
    ("robot",   "Ajan #7-C",  "sleepy"),
    ("human",   "Ajan Demir", "curious"),
    ("unclear", "Ajan ???",   "curious"),
    ("robot",   "Ajan #2-B",  "sleepy"),
]


class Chapter5:
    def __init__(self, screen, gaze, clock, demo_mode):
        self.screen      = screen
        self.gaze        = gaze
        self.clock       = clock
        self.demo        = demo_mode
        self.subs        = SubtitleBar()
        self.efx         = EffectManager()

        self.fig_idx     = 0
        self.current_npc = None
        self.scan_dwell  = 0.0
        self.scan_done   = False
        self.scan_result = None
        self.result_t    = 0.0
        self.shot_fired  = False
        self.shot_t      = 0.0

        self.phase        = "corridor"
        self.start_t      = time.time()
        self.no_gaze_t    = time.time()
        self.phase_t      = time.time()

        self.mirror_dwell = 0.0
        self.final_timer  = 0.0
        self.final_fired  = None
        self.final_npc    = NPC(W//2, H//2 - 30, radius=225, start="curious")

        self._load_figure(0)

        self.subs.say("Çin teknoloji tesisi — steril koridor.", 3.0)
        self.subs.say("Her figürü gözünüzle tarayın. Robot mu, insan mı?", 3.5)

    def _load_figure(self, idx):
        if idx >= len(FIGURES):
            return
        kind, name, expr = FIGURES[idx]
        self.current_npc = NPC(W//2, H//2 - 45, radius=240, start=expr)
        self.scan_dwell  = 0.0
        self.scan_done   = False
        self.scan_result = None
        self.result_t    = 0.0
        self.shot_fired  = False
        self.shot_t      = 0.0

    def run(self):
        font    = get_font(36, bold=True)
        sm_font = get_font(27)

        show_chapter_intro(
            self.screen, self.clock,
            "V", "MAKİNE AYNASI",
            "Çin Teknoloji Tesisi — Steril Koridor",
            [
                "Robot mu, insan mı?",
                "Bakışınız tarar. Sistem karar verir.",
                "Ya ayna size yansıyorsa?",
            ]
        )

        while True:
            dt  = self.clock.tick(60) / 1000.0
            now = time.time()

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

            if self.phase == "corridor":
                if self.fig_idx < len(FIGURES):
                    kind = FIGURES[self.fig_idx][0]
                    npc  = self.current_npc

                    on_face = aktif and npc.is_gazed(gx, gy)
                    if on_face:
                        self.scan_dwell += dt
                    else:
                        self.scan_dwell = max(0.0, self.scan_dwell - dt * 0.3)

                    npc.update(dt, gx if aktif else None, gy if aktif else None)

                    if self.scan_dwell >= SCAN_T and not self.scan_done:
                        self.scan_done   = True
                        self.result_t    = 0.0
                        if kind == "robot":
                            self.scan_result = "ANDROİD TEYİT EDİLDİ"
                        elif kind == "human":
                            self.scan_result = "İNSAN TEYİT EDİLDİ"
                        else:
                            self.scan_result = "DOĞRULAMA BAŞARISIZ"
                        self.subs.say(self.scan_result, 2.5)

                    if self.scan_done:
                        self.result_t += dt
                        if kind == "robot" and self.result_t > 1.2 and not self.shot_fired:
                            self.shot_fired = True
                            self.shot_t     = 0.0
                            self.efx.muzzle(W//2, H//2 - 45)
                            self.efx.hit(W//2, H//2 - 45, color=(220, 60, 30))
                            self.efx.flash((220, 60, 30), dur=0.22, alpha=100)
                        if self.shot_fired:
                            self.shot_t += dt
                        if self.result_t > 2.5:
                            self.fig_idx += 1
                            if self.fig_idx < len(FIGURES):
                                self._load_figure(self.fig_idx)
                            else:
                                self.phase   = "mirror"
                                self.phase_t = now
                                self.subs.say("[ Bir ayna. Duraksıyorsunuz. ]", 3.5)
                else:
                    self.phase   = "mirror"
                    self.phase_t = now

            elif self.phase == "mirror":
                on_mirror = aktif and math.hypot(gx - W//2, gy - H//2) < 195
                if on_mirror:
                    self.mirror_dwell += dt
                else:
                    self.mirror_dwell = max(0.0, self.mirror_dwell - dt * 0.4)

                if self.mirror_dwell >= 2.0 or now - self.phase_t > 8.0:
                    self.phase   = "final"
                    self.phase_t = now
                    self.scan_dwell = 0.0
                    self.subs.say("Son hedef teyit bekleniyor...", 2.5)
                    self.subs.say("[ Göz kamerası 3.5 saniye: ateş et mi? ]", 3.0)

            elif self.phase == "final":
                self.final_timer += dt
                self.final_npc.update(dt, gx if aktif else None, gy if aktif else None)

                on_target = aktif and self.final_npc.is_gazed(gx, gy)
                if on_target:
                    self.scan_dwell += dt
                else:
                    self.scan_dwell = max(0.0, self.scan_dwell - dt * 0.5)

                if self.scan_dwell >= FIRE_T:
                    self.final_fired = True
                    self.efx.muzzle(W//2, H//2 - 30)
                    self.efx.hit(W//2, H//2 - 30, color=(220, 60, 30))
                    self.efx.flash((220, 60, 30), dur=0.3, alpha=130)
                    self.subs.say("[ Ateş edildi. ]", 2.5)
                    self.phase   = "ending"
                    self.phase_t = now

                if self.final_timer >= FIRE_T + 2.0 and self.final_fired is None:
                    self.final_fired = False
                    self.subs.say("[ Bakışınızı çevirdiniz. Hedef geçti. ]", 3.0)
                    self.phase   = "ending"
                    self.phase_t = now

            elif self.phase == "ending":
                if now - self.phase_t > 4.0:
                    fade_to_black(self.screen, self.clock, 1.2)
                    return "next"

            self.efx.update(dt)
            self.subs.update(dt)

            # ── Draw ──
            self.screen.fill(BG)

            # Corridor perspective lines
            for ex, ey in [(0,0),(W,0),(0,H),(W,H),(0,H//2),(W,H//2)]:
                pygame.draw.line(self.screen, (20, 22, 34), (ex, ey), (W//2, H//2), 1)

            pygame.draw.rect(self.screen, (12, 14, 22), (0, 0, W, H//2 - 180))
            pygame.draw.rect(self.screen, (14, 16, 26), (0, H//2 + 180, W, H//2 - 180))

            if self.phase == "corridor" and self.fig_idx < len(FIGURES):
                kind, name, _ = FIGURES[self.fig_idx]
                self.current_npc.draw(self.screen)

                p = min(1.0, self.scan_dwell / SCAN_T)
                dwell_ring(self.screen, W//2, H//2 - 45, p, radius=270, color=MAVI)

                if self.scan_done:
                    col = (200, 60, 60) if "ANDROİD" in self.scan_result else \
                          (60, 200, 100) if "İNSAN" in self.scan_result else \
                          (200, 160, 60)
                    s = font.render(self.scan_result, True, col)
                    s.set_alpha(min(255, int(self.result_t * 400)))
                    self.screen.blit(s, s.get_rect(centerx=W//2, top=H//2 + 300))

                if self.shot_fired and self.shot_t < 0.3:
                    ov = pygame.Surface((W, H), pygame.SRCALPHA)
                    ov.fill((255, 60, 30, int((0.3 - self.shot_t) / 0.3 * 200)))
                    self.screen.blit(ov, (0, 0))

                nm = sm_font.render(name, True, (60, 70, 90))
                self.screen.blit(nm, nm.get_rect(centerx=W//2, top=H//2 + 262))

                prog_s = sm_font.render(f"{self.fig_idx + 1}/6", True, (40, 50, 65))
                self.screen.blit(prog_s, (W - 90, 15))

            elif self.phase == "mirror":
                mirror_npc      = NPC(W//2, H//2, radius=232, start="curious")
                mirror_npc.pox  = -mirror_npc.pox
                mirror_npc.draw(self.screen)
                p = min(1.0, self.mirror_dwell / 2.0)
                dwell_ring(self.screen, W//2, H//2, p, radius=262, color=(180, 100, 255))
                s = font.render("DOĞRULAMA BAŞARISIZ", True, (180, 100, 255))
                s.set_alpha(min(255, int(self.mirror_dwell * 160)))
                self.screen.blit(s, s.get_rect(centerx=W//2, top=H//2 + 292))
                lbl = sm_font.render("[ SEN ]", True, (50, 55, 70))
                self.screen.blit(lbl, lbl.get_rect(centerx=W//2, top=H//2 + 262))

            elif self.phase in ("final", "ending"):
                self.final_npc.draw(self.screen)
                lbl = sm_font.render("SON HEDEF", True, (180, 50, 50))
                self.screen.blit(lbl, lbl.get_rect(centerx=W//2, top=H//2 + 277))

                if self.phase == "final":
                    p = min(1.0, self.final_timer / (FIRE_T + 2.0))
                    dwell_ring(self.screen, W//2, H//2 - 30, p, radius=262, color=(220, 60, 60))
                    gaze_p = min(1.0, self.scan_dwell / FIRE_T)
                    dwell_ring(self.screen, W//2, H//2 - 30, gaze_p, radius=232, color=(255, 100, 50))
                    t_left = max(0.0, FIRE_T + 2.0 - self.final_timer)
                    ts = font.render(f"{t_left:.1f}s", True, (200, 60, 60))
                    self.screen.blit(ts, ts.get_rect(centerx=W//2, top=H//2 + 322))

                if self.phase == "ending" and self.final_fired is not None:
                    a = min(200, int((now - self.phase_t) * 70))
                    ov = pygame.Surface((W, H), pygame.SRCALPHA)
                    ov.fill((0, 0, 0, a))
                    self.screen.blit(ov, (0, 0))

            self.efx.draw(self.screen)

            if aktif and self.phase not in ("mirror",):
                pygame.draw.circle(self.screen, (*MAVI, 140), (int(gx), int(gy)), 9, 1)

            self.subs.draw(self.screen)
            pygame.display.flip()
