"""Chapter 1 — The Calibration"""
import pygame, math, time, sys
from npc import NPC
from ui import (W, H, get_font, SubtitleBar, DialogueChoices,
                dwell_ring, fade_to_black, show_chapter_intro,
                BEYAZ, KOYU, MAVI, GRI)

BG     = (10, 12, 20)
PANEL  = (16, 19, 30)
DOT_R  = 100
DWELL_NEEDED = 1.2

CAL_POSITIONS = [
    (300, 225),   (W//2, 225),   (W-300, 225),
    (300, H//2),  (W//2, H//2),  (W-300, H//2),
    (300, H-225), (W//2, H-225), (W-300, H-225),
]


class Chapter1:
    def __init__(self, screen, gaze, clock, demo_mode):
        self.screen = screen
        self.gaze   = gaze
        self.clock  = clock
        self.demo   = demo_mode
        self.hr     = NPC(W//2, H//2 - 30, radius=292, start="curious")
        self.subs   = SubtitleBar()
        self.dlg    = None

        self.phase      = "intro"
        self.cal_idx    = 0
        self.cal_dwells = [0.0] * 9
        self.cal_done   = [False] * 9

        self.phase_t         = time.time()
        self.ending_t        = 0.0
        self.no_gaze_t       = time.time()
        self._speech_started = False
        self._away_t         = None

    def _start_speech(self):
        if self._speech_started:
            return
        self._speech_started = True
        self.subs.say("Kalibrasyon tamamlandı. İmplant %100 uyumlu.", 3.5)
        self.subs.say("Hoş geldiniz, Ajan. TrueFront sizi bekliyordu.", 3.5)
        self.subs.say("İnsan Kaynakları müdürü sizi karşılıyor.", 3.0)

    def run(self):
        font    = get_font(33)
        sm_font = get_font(24)

        show_chapter_intro(
            self.screen, self.clock,
            "I", "KALİBRASYON",
            "TrueFront Tesisi — İstanbul, 2041",
            [
                "Retina implantınız aktive ediliyor.",
                "Bakışınız artık bir silahtır.",
            ]
        )
        self.phase = "calibration"

        while True:
            dt  = self.clock.tick(60) / 1000.0
            now = time.time()

            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    pygame.quit(); sys.exit()
                if ev.type == pygame.KEYDOWN:
                    if ev.key == pygame.K_ESCAPE:
                        return "done"
                    if ev.key == pygame.K_q:
                        return "ch5"

            if self.demo:
                mx, my = pygame.mouse.get_pos()
                self.gaze.set_pos(mx, my)

            aktif, gx, gy = self.gaze.get()
            if aktif:
                self.no_gaze_t = now
            if not self.demo and now - self.no_gaze_t > 20:
                return "done"

            if self.phase == "calibration":
                if self.cal_idx < 9:
                    dx, dy = CAL_POSITIONS[self.cal_idx]
                    hit = aktif and math.hypot(gx - dx, gy - dy) < DOT_R
                    if hit:
                        self.cal_dwells[self.cal_idx] += dt
                    else:
                        self.cal_dwells[self.cal_idx] = max(0.0, self.cal_dwells[self.cal_idx] - dt * 0.4)
                    if self.cal_dwells[self.cal_idx] >= DWELL_NEEDED:
                        self.cal_done[self.cal_idx] = True
                        self.cal_idx += 1
                else:
                    self.phase   = "dialogue"
                    self.phase_t = now
                    self._start_speech()
                    self.hr.set_expression("happy")

            elif self.phase == "dialogue":
                on_hr = aktif and self.hr.is_gazed(gx, gy)
                if on_hr:
                    self._away_t = None
                    self.hr.set_expression("happy")
                else:
                    if self._away_t is None:
                        self._away_t = now
                    away = now - self._away_t
                    self.hr.set_expression("sad" if away > 4.0 else "curious")

                self.hr.update(dt, gx if aktif else None, gy if aktif else None)

                if self.subs.is_empty() and self.dlg is None:
                    self.dlg = DialogueChoices([
                        ("Hazır olduğumu onaylıyorum", "Göreve devam et"),
                        ("Daha fazla bilgi istiyorum", "Açıklama iste"),
                        ("Sessizlik", "Cevap verme"),
                    ], dwell=2.5)

                if self.dlg:
                    sel = self.dlg.update(aktif, gx, gy, dt)
                    if sel == 0:
                        self.subs.say("HR: Mükemmel. Görev başlıyor.", 2.5)
                        self.phase = "ending"; self.phase_t = now
                        self.hr.set_expression("happy")
                    elif sel == 1:
                        self.subs.say("HR: Bilmeniz gereken tek şey bu: bakın, karar verin.", 3.5)
                        self.phase = "ending"; self.phase_t = now
                        self.hr.set_expression("curious")
                    elif sel == 2:
                        self.subs.say("HR: Sessizlik de bir cevap. İmplant kayıt alıyor.", 3.5)
                        self.phase = "ending"; self.phase_t = now
                        self.hr.set_expression("sad")

            elif self.phase == "ending":
                self.hr.update(dt)
                self.ending_t += dt
                if self.ending_t > 3.5:
                    fade_to_black(self.screen, self.clock, 1.2)
                    return "next"

            self.subs.update(dt)

            # ── Draw ──
            self.screen.fill(BG)
            pygame.draw.rect(self.screen, PANEL, (0, H - 270, W, 270))
            pygame.draw.line(self.screen, (28, 32, 48), (0, H - 270), (W, H - 270), 1)

            if self.phase == "calibration":
                done_n = sum(self.cal_done)
                head = font.render(f"İmplant Kalibrasyonu: {done_n}/9", True, (70, 90, 120))
                self.screen.blit(head, head.get_rect(centerx=W//2, top=27))
                sub_t = sm_font.render("Noktalara odaklanın — bakışınız sistemi kalibre ediyor", True, (40, 52, 72))
                self.screen.blit(sub_t, sub_t.get_rect(centerx=W//2, top=72))

                for i, (dx, dy) in enumerate(CAL_POSITIONS):
                    if self.cal_done[i]:
                        pygame.draw.circle(self.screen, (50, 200, 110), (dx, dy), 36)
                        pygame.draw.circle(self.screen, (30, 140, 70),  (dx, dy), 36, 3)
                    elif i == self.cal_idx:
                        pulse = int(36 + 10 * math.sin(now * 5))
                        pygame.draw.circle(self.screen, MAVI, (dx, dy), pulse)
                        p = self.cal_dwells[i] / DWELL_NEEDED
                        dwell_ring(self.screen, dx, dy, p, radius=DOT_R, color=(100, 255, 180))
                    else:
                        pygame.draw.circle(self.screen, (36, 40, 58), (dx, dy), 18)

            elif self.phase in ("dialogue", "ending"):
                self.hr.draw(self.screen)
                lbl = sm_font.render("İnsan Kaynakları  —  TrueFront Corp.", True, (50, 60, 80))
                self.screen.blit(lbl, lbl.get_rect(centerx=W//2, top=H//2 + 315))

                if self.dlg and self.phase == "dialogue":
                    self.dlg.draw(self.screen)

                if self.phase == "ending":
                    a = min(210, int(self.ending_t * 80))
                    ov = pygame.Surface((W, H), pygame.SRCALPHA)
                    ov.fill((0, 0, 0, a))
                    self.screen.blit(ov, (0, 0))
                    if self.ending_t > 1.5:
                        alpha = min(255, int((self.ending_t - 1.5) * 220))
                        msg = font.render("Sen artık bir araçsın.", True, BEYAZ)
                        msg.set_alpha(alpha)
                        self.screen.blit(msg, msg.get_rect(center=(W//2, H//2)))

            if aktif and self.phase != "ending":
                pygame.draw.circle(self.screen, (*MAVI, 160), (int(gx), int(gy)), 10, 2)

            self.subs.draw(self.screen)
            pygame.display.flip()
