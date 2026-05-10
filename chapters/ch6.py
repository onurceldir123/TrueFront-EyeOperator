"""Chapter 6 — The Return"""
import pygame, math, time, sys
from npc import NPC
from ui import (W, H, get_font, SubtitleBar, dwell_ring,
                fade_to_black, show_chapter_intro,
                BEYAZ, MAVI, KIRMIZI, KOYU)
from effects import EffectManager

BG    = (10, 12, 20)
PANEL = (16, 19, 30)

EXPR_CYCLE   = ["happy", "surprised", "sad", "curious", "happy"]
EYE_CLOSE_T  = 5.0

OBJ_HR     = pygame.Rect(W//2 - 315, H//2 - 330, 630, 660)
OBJ_PHOTO  = pygame.Rect(W - 420,    H - 330,     360, 150)
OBJ_WEAPON = pygame.Rect(90,         H - 300,     300, 150)


class Chapter6:
    def __init__(self, screen, gaze, clock, demo_mode):
        self.screen    = screen
        self.gaze      = gaze
        self.clock     = clock
        self.demo      = demo_mode
        self.subs      = SubtitleBar()
        self.efx       = EffectManager()

        self.hr        = NPC(W//2, H//2 - 45, radius=292, start="happy")
        self.phase     = "normal"
        self.start_t   = time.time()
        self.no_gaze_t = time.time()
        self.phase_t   = time.time()

        self.hr_shot   = False
        self.shot_t    = 0.0
        self.hr_dwell  = 0.0

        self.eye_closed_t   = 0.0
        self.manual_control = False
        self.photos_shown   = False

        self.expr_idx    = 0
        self.expr_t      = 0.0
        self.expr_period = 3.0

        self.away_t      = 0.0
        self.choice_made = None

        self.photo_dwell  = 0.0
        self.weapon_dwell = 0.0

        self.subs.say("TrueFront tesisi — kalibrasyon odası.", 3.0)
        self.subs.say("HR: Bunu yapmak zorunda değilsiniz.", 3.5)
        self.subs.say("HR: İmplant hâlâ aktif. Sadece bakın. Sistem halleder.", 4.0)

    def run(self):
        font    = get_font(33, bold=True)
        sm_font = get_font(27)

        show_chapter_intro(
            self.screen, self.clock,
            "VI", "DÖNÜŞ",
            "TrueFront Tesisi — Kalibrasyon Odası",
            [
                "Her şey başladığı yere döner.",
                "Bir insan karşınızda duruyor.",
                "Bakışınız hâlâ bir silah.",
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

            if not aktif:
                self.eye_closed_t += dt
            else:
                self.eye_closed_t = 0.0

            if self.eye_closed_t >= EYE_CLOSE_T and not self.manual_control:
                self.manual_control = True
                self.photos_shown   = True
                self.subs.say("[ Gözlerinizi açtınız. ]", 2.5)
                self.subs.say("Masada eşinizin ve kızınızın fotoğrafları.", 3.0)
                self.subs.say("İlk defa, ne yaptığınızı bilen bir bakış.", 4.0)

            if not self.hr_shot:
                self.expr_t += dt
                if self.expr_t >= self.expr_period:
                    self.expr_t   = 0.0
                    self.expr_idx = (self.expr_idx + 1) % len(EXPR_CYCLE)
                    self.hr.set_expression(EXPR_CYCLE[self.expr_idx])

            self.hr.update(dt, gx if aktif else None, gy if aktif else None)

            if aktif and not self.hr_shot:
                on_hr = OBJ_HR.collidepoint(int(gx), int(gy))
                if on_hr:
                    self.hr_dwell += dt
                    self.away_t   = 0.0
                else:
                    self.away_t    += dt
                    self.hr_dwell   = max(0.0, self.hr_dwell - dt * 1.5)
                    if self.away_t >= 3.0:
                        self.hr.set_expression("curious")

                if self.hr_dwell >= 3.0:
                    self.hr_shot = True
                    self.shot_t  = 0.0
                    self.efx.muzzle(W//2, H//2 - 45)
                    self.efx.hit(W//2, H//2 - 45, color=(220, 60, 30))
                    self.efx.flash((220, 40, 40), dur=0.35, alpha=140)
                    self.subs.say("[ Ateş edildi. HR düşüyor. ]", 3.0)
                    self.subs.say("Sistem: Görev tamamlandı. Tebrikler.", 3.5)

            if self.hr_shot:
                self.shot_t += dt
                if self.shot_t > 6.0:
                    fade_to_black(self.screen, self.clock, 1.5)
                    self._show_credits(font, sm_font)
                    return "done"

            if self.photos_shown and aktif:
                if OBJ_PHOTO.collidepoint(int(gx), int(gy)):
                    self.photo_dwell += dt
                    if self.photo_dwell >= 4.0 and self.choice_made is None:
                        self.choice_made = "photo"
                        self.subs.say("[ Fotoğraflara baktınız. ]", 3.0)
                        self.subs.say("Kızınızın gözleri. Eşinizin gülüşü.", 3.5)
                else:
                    self.photo_dwell = max(0.0, self.photo_dwell - dt)

                if OBJ_WEAPON.collidepoint(int(gx), int(gy)):
                    self.weapon_dwell += dt
                    if self.weapon_dwell >= 4.0 and self.choice_made is None:
                        self.choice_made = "weapon"
                        self.subs.say("[ Silaha baktınız. ]", 3.0)
                        self.subs.say("Sistem kayıt alıyor.", 2.5)
                else:
                    self.weapon_dwell = max(0.0, self.weapon_dwell - dt)

            elapsed = now - self.start_t
            if elapsed > 90 and self.choice_made is not None and not self.hr_shot:
                fade_to_black(self.screen, self.clock, 1.5)
                self._show_credits(font, sm_font)
                return "done"

            self.efx.update(dt)
            self.subs.update(dt)

            # ── Draw ──
            self.screen.fill(BG)
            pygame.draw.rect(self.screen, PANEL, (0, H - 300, W, 300))
            pygame.draw.rect(self.screen, (14, 16, 26), (0, 0, W, H // 4))
            pygame.draw.line(self.screen, (28, 32, 48), (0, H - 300), (W, H - 300), 1)

            if not self.hr_shot:
                self.hr.draw(self.screen)
                lbl = sm_font.render("İnsan Kaynakları  —  TrueFront Corp.", True, (50, 60, 80))
                self.screen.blit(lbl, lbl.get_rect(centerx=W//2, top=H//2 + 322))
                if self.hr_dwell > 0 and aktif:
                    dwell_ring(self.screen, W//2, H//2 - 45,
                               min(1.0, self.hr_dwell / 3.0),
                               radius=315, color=(220, 60, 60))
            else:
                alpha = min(200, int(self.shot_t * 60))
                ov = pygame.Surface((W, H), pygame.SRCALPHA)
                ov.fill((200, 30, 30, alpha if self.shot_t < 0.4 else 0))
                self.screen.blit(ov, (0, 0))
                msg = sm_font.render("[ Sistem: Görev kaydı oluşturuldu ]", True, (60, 70, 90))
                self.screen.blit(msg, msg.get_rect(centerx=W//2, centery=H//2))

            self.efx.draw(self.screen)

            if self.photos_shown:
                ph_col = (60, 80, 60) if self.photo_dwell < 0.1 else (80, 130, 80)
                pygame.draw.rect(self.screen, ph_col, OBJ_PHOTO, border_radius=6)
                pygame.draw.rect(self.screen, (80, 100, 80), OBJ_PHOTO, 2, border_radius=6)
                ph_lbl = sm_font.render("Aile Fotoğrafı", True, (160, 200, 160))
                self.screen.blit(ph_lbl, ph_lbl.get_rect(center=OBJ_PHOTO.center))
                if self.photo_dwell > 0:
                    dwell_ring(self.screen, OBJ_PHOTO.centerx, OBJ_PHOTO.centery,
                               min(1.0, self.photo_dwell / 4.0), radius=82, color=(80, 200, 100))

                wp_col = (70, 40, 40) if self.weapon_dwell < 0.1 else (120, 60, 60)
                pygame.draw.rect(self.screen, wp_col, OBJ_WEAPON, border_radius=6)
                pygame.draw.rect(self.screen, (100, 50, 50), OBJ_WEAPON, 2, border_radius=6)
                wp_lbl = sm_font.render("Silah", True, (200, 140, 140))
                self.screen.blit(wp_lbl, wp_lbl.get_rect(center=OBJ_WEAPON.center))
                if self.weapon_dwell > 0:
                    dwell_ring(self.screen, OBJ_WEAPON.centerx, OBJ_WEAPON.centery,
                               min(1.0, self.weapon_dwell / 4.0), radius=82, color=(220, 80, 80))

            if not aktif and not self.manual_control:
                p     = min(1.0, self.eye_closed_t / EYE_CLOSE_T)
                bar_w = int(W * p)
                pygame.draw.rect(self.screen, (50, 60, 80), (0, 0, bar_w, 6))
                hint = sm_font.render("Gözlerinizi kapatın...", True, (40, 50, 65))
                self.screen.blit(hint, (15, 12))

            if aktif:
                pygame.draw.circle(self.screen, (*MAVI, 140), (int(gx), int(gy)), 9, 2)

            self.subs.draw(self.screen)
            pygame.display.flip()

    def _show_credits(self, font, sm_font):
        lines = [
            "TrueFront: Eye of the Operator",
            "",
            "İlk defa, ne yaptığınızı bilen bir bakış.",
            "",
            "Bakışınız kaydedildi.",
            "",
            "[ Demo Sonu ]",
            "",
            "Esc — Çıkmak için",
        ]
        t = 0.0
        while True:
            dt = self.clock.tick(60) / 1000.0
            t += dt
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    pygame.quit(); sys.exit()
                if ev.type == pygame.KEYDOWN:
                    return

            self.screen.fill((4, 4, 8))
            alpha = min(255, int(t * 150))
            y = H // 2 - len(lines) * 42 // 2
            for line in lines:
                if line:
                    bold = line.startswith("TrueFront") or line.startswith("[")
                    f    = get_font(39, bold=bold) if bold else sm_font
                    col  = (180, 210, 255) if bold else (100, 120, 150)
                    s    = f.render(line, True, col)
                    s.set_alpha(alpha)
                    self.screen.blit(s, s.get_rect(centerx=W//2, top=y))
                y += 48
            pygame.display.flip()
