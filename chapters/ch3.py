"""Chapter 3 — The Daughter's Call"""
import pygame, math, time, random, sys
from npc import NPC
from ui import (W, H, get_font, SubtitleBar, word_wrap,
                draw_crosshair, dwell_ring, fade_to_black, show_round_instructions,
                BEYAZ, MAVI, KIRMIZI)
from effects import EffectManager
import audio

BG       = (10, 16, 30)
CALL_T   = 25.0
END_T    = 95.0
PANEL_W  = 480
DRONE_R  = 21
UZGUN_LIM = 4.5

_river_w = W - PANEL_W
_pcx     = W - PANEL_W // 2          # panel center x
_NPC_Y   = int(H * 0.30)             # daughter face Y (upper third of panel)
_NPC_R   = 155                       # smaller radius — leaves room for chat

# ── Daughter dialogue ────────────────────────────────────────────────
# Each entry: (text, expression)
_OPENING = [
    ("Baba! Seni görünce çok mutlu oldum.",                "happy"),
    ("Neredesin? Arkanda orman gibi görünüyor.",           "curious"),
    ("Seni çok özledim. Bilmiyorsun ne kadar.",            "melancholy"),
]

# Phase 1 — innocent stories, light curiosity (15-50s)
_STORIES = [
    ("Bugün okulda resim yaptım. Seni çizdim, bilir misin?",     "happy"),
    ("Öğretmenim 'babanı anlat' dedi. En uzun anlatan ben oldum.", "happy"),
    ("Bu hafta sınıfımın en iyi öğrencisiyim. Söylemek istedim.", "happy"),
    ("Köpeğimiz hasta baba. Veterinere götürdük, iyileşecekmiş.", "pensive"),
    ("Senin için bir şarkı öğrendim. Döndüğünde çalarım sana.",   "happy"),
    ("Nerede çalışıyorsun tam olarak? Amazon mı dedin geçen?",    "curious"),
    ("Haberlerde o ormanları gösterdiler. Sen orada mısın?",      "curious"),
    ("Tehlikeli mi orada? Güvende misin baba?",                   "worried"),
    ("Dronlar varmış haberlerde sürekli. Siz de kullanıyor musunuz?", "curious"),
    ("Ne iş yapıyorsunuz orada tam olarak?",                      "pensive"),
    ("Annem 'babanın işi çok önemli' diyor. Neden önemli?",       "curious"),
]

# Phase 2 — deeper feelings (50-70s)
_EMOTIONAL = [
    ("Seni çok özlüyorum. Her gece pencereden bakıyorum.",        "melancholy"),
    ("Annem bazen fotoğrafına bakıyor. O da özlüyor seni.",       "sad"),
    ("Doğum günümde gelecek misin? Üç ay kaldı, sayıyorum.",      "pensive"),
    ("Büyüyünce seni hiç bırakmam böyle. Söz.",                   "melancholy"),
    ("Seni seviyorum baba. Sadece bunu söylemek istedim.",        "happy"),
    ("Bazen rüyamda geliyorsun. Sonra uyanıyorum, orada değilsin.", "sad"),
    ("Neden bu kadar uzakta çalışmak zorundasın?",                "worried"),
    ("Sesin bile olsa yeter. Konuşmak istiyordum sadece.",        "melancholy"),
]

# When player ignores daughter (escalating sadness)
_SAD_LINES = [
    ("Baba... bana bakıyor musun?",                               "pensive"),
    ("Nereye bakıyorsun? Ben buradayım.",                         "worried"),
    ("Meşgul müsün yine, baba?",                                  "sad"),
    ("Sesimi duyuyor musun?",                                     "sad"),
    ("Lütfen... biraz zaman ayır bana.",                          "sad"),
    ("Ne zaman geleceksin? Söylesene.",                           "sad"),
    ("Seni her gün bekliyorum. Bilmiyorsun.",                     "melancholy"),
    ("Telefonu kapatma. Biraz daha konuşalım.",                   "melancholy"),
    ("Neden hep başka yere bakıyorsun?",                          "sad"),
    ("Annem de böyle yapıyor. Konuşurken hep başka yere bakar.", "melancholy"),
]

# Closing sequence
_CLOSING = [
    ("Görüşmek istedim sadece. Seninle konuşmak güzel.",          "melancholy"),
    ("Annem çağırıyor. Az sonra akşam yemeği.",                   "pensive"),
    ("Dikkat et kendine, tamam mı? Söz ver.",                     "worried"),
    ("Seni seviyorum baba.",                                       "sad"),
]


# ── Phone chat bubble renderer ───────────────────────────────────────

class PhoneChat:
    MAX   = 5
    FONT  = None

    def __init__(self, panel_x, panel_w):
        self.px  = panel_x
        self.pw  = panel_w
        self._msgs = []   # {'text', 'alpha', 'lines', 'bw', 'bh'}
        self._typing_t  = 0.0   # >0 → show typing dots

    def add(self, text):
        f    = self._get_font()
        mw   = self.pw - 56
        lines = word_wrap(f, text, mw - 20)
        bw   = min(mw, max(f.size(l)[0] for l in lines) + 28)
        bh   = len(lines) * 31 + 16
        self._msgs.append({'text': text, 'alpha': 0.0, 'lines': lines, 'bw': bw, 'bh': bh})
        if len(self._msgs) > self.MAX:
            self._msgs.pop(0)
        self._typing_t = 0.0

    def start_typing(self):
        self._typing_t = max(self._typing_t, 1.8)

    def update(self, dt):
        for m in self._msgs:
            m['alpha'] = min(255.0, m['alpha'] + 340 * dt)
        self._typing_t = max(0.0, self._typing_t - dt)

    def draw(self, surf, chat_bottom_y):
        f = self._get_font()
        y = chat_bottom_y

        # Typing dots
        if self._typing_t > 0:
            n_dots = int(time.time() * 2.2) % 3 + 1
            dots   = "  ● " * n_dots
            ds     = get_font(20).render(dots, True, (70, 110, 170))
            ds.set_alpha(int(min(255, self._typing_t * 400)))
            surf.blit(ds, (self.px + 18, y - 26))
            y -= 32

        # Messages newest-first upward
        for msg in reversed(self._msgs[-4:]):
            bx = self.px + 18
            by = y - msg['bh']
            a  = int(msg['alpha'])

            bg = pygame.Surface((msg['bw'], msg['bh']), pygame.SRCALPHA)
            pygame.draw.rect(bg, (22, 42, 76, int(a * 0.88)),
                             (0, 0, msg['bw'], msg['bh']), border_radius=11)
            pygame.draw.rect(bg, (50, 90, 155, min(255, a)),
                             (0, 0, msg['bw'], msg['bh']), 2, border_radius=11)
            surf.blit(bg, (bx, by))

            ty = by + 8
            for line in msg['lines']:
                ls = f.render(line, True, (170, 210, 255))
                ls.set_alpha(a)
                surf.blit(ls, (bx + 14, ty))
                ty += 31

            y = by - 7

    @staticmethod
    def _get_font():
        if PhoneChat.FONT is None:
            PhoneChat.FONT = get_font(24)
        return PhoneChat.FONT


# ── Drone ────────────────────────────────────────────────────────────

class Drone:
    def __init__(self):
        spd = random.uniform(110, 175)
        if random.random() < 0.4:   # 40% from left
            self.x  = float(-45)
            self.dx =  spd
        else:
            self.x  = float(W + 45)
            self.dx = -spd
        self.y      = random.uniform(80, H - 80)
        self.alive  = True
        self.fire_t = 0.0

    def update(self, dt):
        self.x += self.dx * dt

    def draw(self, surf):
        x, y = int(self.x), int(self.y)
        pygame.draw.circle(surf, (80, 140, 200),  (x, y), DRONE_R)
        pygame.draw.circle(surf, (140, 200, 255), (x, y), DRONE_R, 3)
        for angle in [0, 90, 180, 270]:
            a  = math.radians(angle)
            ex = x + int(math.cos(a) * 27)
            ey = y + int(math.sin(a) * 27)
            pygame.draw.circle(surf, (100, 160, 220), (ex, ey), 6)


# ── Chapter 3 ────────────────────────────────────────────────────────

class Chapter3:
    def __init__(self, screen, gaze, clock, demo_mode):
        self.screen = screen
        self.gaze   = gaze
        self.clock  = clock
        self.demo   = demo_mode

        self.subs   = SubtitleBar()          # ARIA / system messages
        self.efx    = EffectManager()
        self.phone  = PhoneChat(_river_w, PANEL_W)

        self.daughter = NPC(_pcx, _NPC_Y, radius=_NPC_R, start="curious")

        self.call_active  = False
        self.call_started = 0.0

        self.drones    = []
        self.spawn_t   = 0.0
        self.start_t   = time.time()
        self.no_gaze_t = time.time()

        self.crosshair_x = float(_river_w // 2)
        self.crosshair_y = float(H // 2)
        self.relation    = 0.5
        self.away_t      = 0.0

        self.final_t     = 0.0
        self.bullet_t    = 0.0
        self.phase       = "combat"
        self.drone_kills = 0

        # Dialogue state
        self._dlg_cd      = 0.0
        self._story_idx   = 0
        self._emo_idx     = 0
        self._sad_idx     = 0
        self._open_idx    = 0
        self._prev_looked = False

        self.subs.say("[ ARIA ] Amazon nehri operasyonu devam ediyor.", 3.0)
        self.subs.say("[ ARIA ] Savunma dronlarını durdurun. Bakış = ateş.", 3.0)

    # ── Dialogue helpers ──────────────────────────────────────────────

    def _say(self, text, expr, cooldown=5.5):
        """Add message to phone chat + set expression."""
        if self._dlg_cd > 0:
            return
        self.phone.add(text)
        self.daughter.set_expression(expr)
        self._dlg_cd = cooldown

    def _say_force(self, text, expr, cooldown=4.5):
        """Add message ignoring cooldown."""
        self.phone.add(text)
        self.daughter.set_expression(expr)
        self._dlg_cd = cooldown

    def _pick_story(self):
        entry = _STORIES[self._story_idx % len(_STORIES)]
        self._story_idx += 1
        return entry

    def _pick_emotional(self):
        entry = _EMOTIONAL[self._emo_idx % len(_EMOTIONAL)]
        self._emo_idx += 1
        return entry

    def _pick_sad(self, tier):
        idx = min(tier, len(_SAD_LINES) - 1)
        return _SAD_LINES[idx]

    # ── Main loop ────────────────────────────────────────────────────

    def run(self):
        audio.play_music("ch3")
        font    = get_font(33)
        sm_font = get_font(24)
        kf      = get_font(20)
        bg_off  = 0.0

        show_round_instructions(
            self.screen, self.clock,
            "KIZIN ÇAĞRISI",
            [
                "Dronları bakışınızla durdurun.",
                "Telefon ekranına bakarak kızınızla konuşun.",
                "İlişkiniz bakışınıza bağlı.",
            ]
        )
        self.start_t   = time.time()
        self.no_gaze_t = time.time()

        while True:
            dt      = self.clock.tick(60) / 1000.0
            now     = time.time()
            elapsed = now - self.start_t

            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    pygame.quit(); sys.exit()
                if ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE:
                    audio.stop_music()
                    return ("menu", 0)

            if self.demo:
                mx, my = pygame.mouse.get_pos()
                self.gaze.set_pos(mx, my)

            aktif, gx, gy = self.gaze.get()
            if aktif:
                self.no_gaze_t = now
            if not self.demo and now - self.no_gaze_t > 20:
                audio.stop_music()
                return ("menu", 0)

            self._dlg_cd = max(0.0, self._dlg_cd - dt)

            if aktif:
                self.crosshair_x += (gx - self.crosshair_x) * min(1.0, dt * 10)
                self.crosshair_y += (gy - self.crosshair_y) * min(1.0, dt * 10)

            # ── Call trigger ──────────────────────────────────────────
            if elapsed >= CALL_T and not self.call_active and self.phase == "combat":
                self.call_active  = True
                self.call_started = now
                self.phase        = "call"
                self.daughter.set_expression("happy")
                self.subs.say("[ Telefon çalıyor — KIZ ]", 2.5)
                # First opening line
                text, expr = _OPENING[self._open_idx % len(_OPENING)]
                self._open_idx += 1
                self._say_force(text, expr)

            # ── Daughter interaction ───────────────────────────────────
            if self.phase in ("call", "closing"):
                looking = aktif and gx >= _river_w
                call_elapsed = now - self.call_started

                if looking:
                    self.away_t  = 0.0
                    self.relation = min(1.0, self.relation + dt * 0.07)

                    # Second opening line when first looked
                    if not self._prev_looked and self._open_idx < len(_OPENING):
                        text, expr = _OPENING[self._open_idx]
                        self._open_idx += 1
                        self._say_force(text, expr, cooldown=4.0)

                    # Phase-based story lines while looking (with cooldown)
                    elif self._dlg_cd <= 0:
                        if call_elapsed < 20:
                            # Still opening phase — idle happy expression
                            self.daughter.set_expression("happy")
                        elif call_elapsed < 52:
                            text, expr = self._pick_story()
                            self._say(text, expr)
                        else:
                            text, expr = self._pick_emotional()
                            self._say(text, expr)

                    # Typing hint when about to speak
                    elif self._dlg_cd < 2.5 and call_elapsed > 18:
                        self.phone.start_typing()
                        self.daughter.set_expression("happy")
                    else:
                        self.daughter.set_expression("happy")

                else:
                    # Only penalize when actively looking at combat side, not phone
                    if aktif and gx < _river_w:
                        self.away_t  += dt
                        self.relation = max(0.0, self.relation - dt * 0.045)
                    else:
                        self.away_t = max(0.0, self.away_t - dt * 0.5)

                    if self.away_t > UZGUN_LIM:
                        tier = min(int(self.away_t / UZGUN_LIM) - 1, len(_SAD_LINES) - 1)
                        text, expr = self._pick_sad(tier)
                        self._say(text, expr, cooldown=5.0)
                        self.daughter.set_expression(expr)
                    else:
                        self.daughter.set_expression("curious")

                self._prev_looked = looking
                self.daughter.update(dt,
                                     int(gx) if aktif else _pcx,
                                     int(gy) if aktif else _NPC_Y)

                # Drone spawning during call
                self.spawn_t -= dt
                if self.spawn_t <= 0:
                    self.spawn_t = 1.3 + random.uniform(-0.3, 0.3)
                    self.drones.append(Drone())

            # Combat-only drone spawning
            if self.phase == "combat":
                self.spawn_t -= dt
                if self.spawn_t <= 0:
                    self.spawn_t = 0.9 + random.uniform(-0.2, 0.2)
                    self.drones.append(Drone())

            # ── Drone shooting ────────────────────────────────────────
            self.bullet_t = max(0.0, self.bullet_t - dt)
            for d in self.drones:
                d.update(dt)
                if aktif:
                    dist = math.hypot(self.crosshair_x - d.x, self.crosshair_y - d.y)
                    if dist < 82:
                        d.fire_t += dt
                        if self.bullet_t <= 0:
                            audio.play_sfx('shoot')
                            self.efx.tracer(self.crosshair_x, self.crosshair_y, d.x, d.y)
                            self.bullet_t = 0.07
                        if d.fire_t > 0.25:
                            d.alive = False
                            self.drone_kills += 1
                            audio.play_sfx('drone_hit')
                            self.efx.muzzle(self.crosshair_x, self.crosshair_y)
                            self.efx.hit(d.x, d.y, color=(80, 150, 220))
                    else:
                        d.fire_t = max(0.0, d.fire_t - dt * 2)
            self.drones = [d for d in self.drones if d.alive and -65 < d.x < W + 65]

            # ── Closing phase ─────────────────────────────────────────
            if elapsed > END_T - 12 and self.phase == "call":
                self.phase    = "closing"
                self.final_t  = 0.0
                self._dlg_cd  = 0.0
                self.daughter.set_expression("sad")
                for text, expr in _CLOSING:
                    self.phone.add(text)
                self.subs.say("[ Bağlantı kesiliyor... ]", 3.5)

            if self.phase == "closing":
                self.final_t += dt
                if self.final_t > 12.0:
                    audio.stop_music()
                    ch3_score = int(self.relation * 100) + self.drone_kills * 10
                    self._show_end_screen(ch3_score)
                    return ("done", ch3_score)

            self.efx.update(dt)
            self.phone.update(dt)
            bg_off += dt * 60
            self.subs.update(dt)

            # ── Draw ──────────────────────────────────────────────────
            self.screen.fill(BG)

            # Left: river / combat area
            pygame.draw.rect(self.screen, (8, 14, 28), (0, 0, _river_w, H))
            for i in range(12):
                ry = (i * 150 - int(bg_off) % 150)
                pygame.draw.line(self.screen, (14, 22, 42), (0, ry), (_river_w, ry), 1)

            for d in self.drones:
                d.draw(self.screen)
                if d.fire_t > 0:
                    dwell_ring(self.screen, int(d.x), int(d.y),
                               d.fire_t / 0.25, radius=36, color=(255, 100, 100))

            if aktif and self.crosshair_x < _river_w:
                draw_crosshair(self.screen, self.crosshair_x, self.crosshair_y)

            self.efx.draw(self.screen)

            # ── Phone panel ───────────────────────────────────────────
            pygame.draw.rect(self.screen, (9, 13, 24), (_river_w, 0, PANEL_W, H))
            pygame.draw.line(self.screen, (30, 38, 60), (_river_w, 0), (_river_w, H), 2)

            # Phone screen frame
            frame_m = 16
            frame_r = pygame.Rect(_river_w + frame_m, frame_m,
                                  PANEL_W - frame_m * 2, H - frame_m * 2)
            pygame.draw.rect(self.screen, (14, 20, 38), frame_r, border_radius=22)
            pygame.draw.rect(self.screen, (35, 52, 90), frame_r, 2, border_radius=22)

            # Status bar
            self._draw_status_bar(kf, now)

            if self.call_active:
                # Daughter face
                self.daughter.draw(self.screen)

                # Name label under face
                nl = kf.render("KIZ", True, (55, 85, 135))
                self.screen.blit(nl, nl.get_rect(centerx=_pcx, top=_NPC_Y + _NPC_R + 10))

                # Call duration
                call_elapsed = now - self.call_started
                mins = int(call_elapsed) // 60
                secs = int(call_elapsed) % 60
                tl = kf.render(f"{mins:02d}:{secs:02d}", True, (40, 65, 105))
                self.screen.blit(tl, tl.get_rect(centerx=_pcx, top=_NPC_Y + _NPC_R + 32))

                # Chat bubbles — from just above relation bar upward
                chat_bottom = H - 115
                self.phone.draw(self.screen, chat_bottom)

                # Relation bar
                self._draw_relation_bar(sm_font)

            else:
                # Incoming call animation
                pulse = 0.5 + 0.5 * math.sin(now * 4.0)
                r_outer = int(60 + pulse * 14)
                pygame.draw.circle(self.screen, (25, 45, 80), (_pcx, _NPC_Y), r_outer, 2)
                pygame.draw.circle(self.screen, (35, 60, 110), (_pcx, _NPC_Y), r_outer - 16, 2)
                wl = sm_font.render("KIZ  ·  arıyor...", True, (45, 70, 115))
                self.screen.blit(wl, wl.get_rect(centerx=_pcx, centery=_NPC_Y + 80))
                tl = kf.render(
                    f"{ max(0, int(CALL_T - elapsed)) }s",
                    True, (35, 52, 82))
                self.screen.blit(tl, tl.get_rect(centerx=_pcx, top=_NPC_Y + 115))

            # Score overlay (top-right corner of panel)
            sc_val = int(self.relation * 100) + self.drone_kills * 10
            sc_s   = kf.render(f"Puan {sc_val}", True, (55, 100, 55))
            self.screen.blit(sc_s, sc_s.get_rect(right=W - 24, top=24))

            self.subs.draw(self.screen)
            pygame.display.flip()

    # ── Draw helpers ─────────────────────────────────────────────────

    def _show_end_screen(self, score):
        if self.relation >= 0.5:
            line = "Bugün seninle konuşabildiğime çok sevindim, baba. Lütfen tekrar ara."
            expr = "melancholy"
        else:
            line = "Meşguldün yine... Anlarım baba. Anlarım."
            expr = "sad"

        self.daughter.set_expression(expr)
        self.phone.add(line)

        title_f = get_font(50, bold=True)
        sc_f    = get_font(30)
        sm_f    = get_font(24)
        kf      = get_font(20)
        t = 0.0

        while True:
            dt = self.clock.tick(60) / 1000.0
            t += dt

            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    pygame.quit(); sys.exit()
                if ev.type == pygame.KEYDOWN:
                    fade_to_black(self.screen, self.clock, 0.8)
                    return

            if t > 8.0:
                fade_to_black(self.screen, self.clock, 0.8)
                return

            self.phone.update(dt)
            self.daughter.update(dt, _pcx, _NPC_Y)

            self.screen.fill(BG)

            # Left — mission summary
            pygame.draw.rect(self.screen, (6, 10, 20), (0, 0, _river_w, H))

            ts = title_f.render("GÖREV TAMAMLANDI", True, (60, 120, 200))
            self.screen.blit(ts, ts.get_rect(centerx=_river_w // 2, centery=H // 2 - 90))

            ss = sc_f.render(f"Toplam Puan: {score}", True, (100, 160, 100))
            self.screen.blit(ss, ss.get_rect(centerx=_river_w // 2, centery=H // 2 - 20))

            rel_label = "Bağlantı: Güçlü" if self.relation >= 0.5 else "Bağlantı: Zayıf"
            rel_col   = (80, 200, 120) if self.relation >= 0.5 else (200, 80, 80)
            rs = sm_f.render(rel_label, True, rel_col)
            self.screen.blit(rs, rs.get_rect(centerx=_river_w // 2, centery=H // 2 + 35))

            ds = sm_f.render(
                f"Drone: {self.drone_kills}   İlişki: %{int(self.relation * 100)}",
                True, (55, 80, 110))
            self.screen.blit(ds, ds.get_rect(centerx=_river_w // 2, centery=H // 2 + 80))

            a = int(150 + 100 * math.sin(t * 2.5))
            hint = sm_f.render("[ herhangi bir tuş — ana menü ]", True, (40, 60, 100))
            hint.set_alpha(a)
            self.screen.blit(hint, hint.get_rect(centerx=_river_w // 2, centery=H // 2 + 145))

            # Right — phone panel
            pygame.draw.rect(self.screen, (9, 13, 24), (_river_w, 0, PANEL_W, H))
            pygame.draw.line(self.screen, (30, 38, 60), (_river_w, 0), (_river_w, H), 2)
            frame_m = 16
            frame_r = pygame.Rect(_river_w + frame_m, frame_m,
                                  PANEL_W - frame_m * 2, H - frame_m * 2)
            pygame.draw.rect(self.screen, (14, 20, 38), frame_r, border_radius=22)
            pygame.draw.rect(self.screen, (35, 52, 90), frame_r, 2, border_radius=22)

            self.daughter.draw(self.screen)
            nl = kf.render("KIZ", True, (55, 85, 135))
            self.screen.blit(nl, nl.get_rect(centerx=_pcx, top=_NPC_Y + _NPC_R + 10))
            self.phone.draw(self.screen, H - 115)
            self._draw_relation_bar(sm_f)

            pygame.display.flip()

    def _draw_status_bar(self, font, now):
        """Phone top status bar: signal dots + encryption label."""
        bx = _river_w + 30
        by = 30
        # Signal dots
        for i in range(4):
            col = (60, 100, 180) if i < 3 else (30, 48, 80)
            h   = 5 + i * 4
            pygame.draw.rect(self.screen, col, (bx + i * 9, by + (16 - h), 7, h))
        # Label
        lbl = font.render("●  şifreli hat", True, (35, 55, 95))
        self.screen.blit(lbl, lbl.get_rect(centerx=_pcx, top=by + 2))

    def _draw_relation_bar(self, font):
        """Connection quality / relation bar at bottom of phone panel."""
        bar_w = PANEL_W - 80
        bar_x = _river_w + 40
        bar_y = H - 80
        pygame.draw.rect(self.screen, (18, 24, 40),
                         (bar_x, bar_y, bar_w, 12), border_radius=6)
        fill = int(bar_w * self.relation)
        col  = (50, 200, 100) if self.relation > 0.5 else (200, 80, 50)
        if fill > 0:
            pygame.draw.rect(self.screen, col,
                             (bar_x, bar_y, fill, 12), border_radius=6)
        lbl = font.render("Bağlantı kalitesi", True, (35, 50, 75))
        self.screen.blit(lbl, (bar_x, bar_y - 26))
        pct = font.render(f"%{int(self.relation * 100)}", True, (40, 60, 90))
        self.screen.blit(pct, (bar_x + bar_w + 8, bar_y - 4))
