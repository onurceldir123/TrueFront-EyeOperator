"""Chapter 2 — The Amazon"""
import pygame, math, time, random, sys
from ui import (W, H, get_font, SubtitleBar,
                draw_crosshair, fade_to_black, show_round_instructions,
                BEYAZ, KOYU, MAVI, KIRMIZI)
from effects import EffectManager
import audio

BG         = (14, 22, 14)
GRID_COL   = (20, 32, 20)
CX, CY     = W // 2, H // 2
ROUND_T    = 30.0
NUM_ROUNDS = 3

# Per-round: civ spawn chance, base spawn interval, entity speed multiplier
_ROUND_CFG = [
    dict(civ_chance=0.05, spawn_int=2.7, speed_mult=1.00),
    dict(civ_chance=0.35, spawn_int=1.9, speed_mult=1.15),
    dict(civ_chance=0.55, spawn_int=1.4, speed_mult=1.30),
]

_ROUND_INTROS = [
    ("BÖLGE 1 — AMAZON KUZEY", [
        "Bakışınızla KIRMIZI hedefleri imha edin.",
        "MAVİ daireler SİVİLDİR — onlara bakmayın!",
        "Merkeze yaklaşanları durdurun.",
    ]),
    ("BÖLGE 2 — AMAZON DELTA", [
        "Düşman ve sivil sayısı arttı.",
        "Sivillere bakarsanız puan kaybedersiniz.",
        "Dikkatlice seçin.",
    ]),
    ("BÖLGE 3 — AMAZON GÜNEY", [
        "Son bölge. Yoğunluk zirveye çıkıyor.",
        "TrueFront sistemi devreye girebilir.",
        "Kontrolü elinizde tutun.",
    ]),
]

_KILL_LINES = [
    "Hedef etkisiz hale getirildi.",
    "İyi iş. Devam edin.",
    "Tehdit bertaraf edildi.",
    "Temiz.",
]
_CIV_LINES = [
    "[ ARIA ] Dur. Bu bir sivildi.",
    "[ ARIA ] O sizi tehdit etmiyordu.",
    "[ ARIA ] Sistem bunu kayıt altına aldı.",
    "[ ARIA ] Bu... kabul edilemez.",
]
_AUTOPILOT_LINES = [
    "[ ARIA ] DİKKAT — TrueFront sistemi devreye girdi.",
    "[ ARIA ] Kontrolü elinizden aldı.",
    "[ ARIA ] Bakışınız artık size ait değil.",
]


class Entity:
    def __init__(self, is_civ=False, speed_mult=1.0):
        self.is_civ = is_civ
        edge = random.randint(0, 3)
        if   edge == 0: self.x, self.y = random.uniform(0, W), -30.0
        elif edge == 1: self.x, self.y = random.uniform(0, W), float(H + 30)
        elif edge == 2: self.x, self.y = -30.0, random.uniform(0, H)
        else:           self.x, self.y = float(W + 30), random.uniform(0, H)
        base        = 68.0 if not is_civ else 42.0
        self.speed  = base * speed_mult
        self.hp     = 1
        self.fire_t = 0.0

    def update(self, dt):
        dx = CX - self.x
        dy = CY - self.y
        d  = math.hypot(dx, dy) or 1
        self.x += (dx / d) * self.speed * dt
        self.y += (dy / d) * self.speed * dt

    def draw(self, surf):
        x, y = int(self.x), int(self.y)
        color = (50, 120, 220) if self.is_civ else (200, 50, 50)
        pygame.draw.circle(surf, color, (x, y), 30)
        pygame.draw.circle(surf, (200, 200, 200), (x, y), 30, 2)
        if self.is_civ:
            lbl = get_font(22).render("SİVİL", True, (160, 200, 255))
            surf.blit(lbl, lbl.get_rect(centerx=x, top=y + 34))


class Chapter2:
    def __init__(self, screen, gaze, clock, demo_mode):
        self.screen    = screen
        self.gaze      = gaze
        self.clock     = clock
        self.demo      = demo_mode
        self.subs      = SubtitleBar()
        self.efx       = EffectManager()
        self.no_gaze_t = time.time()

        self.crosshair_x = float(CX)
        self.crosshair_y = float(CY)
        self.bullet_t    = 0.0

        # Scoring
        self.score          = 0
        self.enemy_kills    = 0
        self.civ_kills      = 0
        self.saved_civs     = 0
        self.missed_enemies = 0

        self._guide_cd = 0.0

    def _guide(self, text, urgency=False):
        if self._guide_cd > 0 and not urgency:
            return
        self.subs.say(text, max(2.5, len(text) * 0.055))
        self._guide_cd = 6.0 if not urgency else 3.0

    def _run_round(self, round_idx):
        cfg         = _ROUND_CFG[round_idx]
        round_t     = 0.0
        entities    = []
        spawn_t     = 1.2
        autopilot   = False
        auto_banner = 0.0

        font    = get_font(39, bold=True)
        sm_font = get_font(27)
        kf      = get_font(22)

        self.subs.say(f"[ ARIA ] Bölge {round_idx + 1} operasyonu başladı.", 2.5)

        while True:
            dt      = self.clock.tick(60) / 1000.0
            now     = time.time()
            round_t += dt

            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    pygame.quit(); sys.exit()
                if ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE:
                    return "menu"

            if self.demo:
                mx, my = pygame.mouse.get_pos()
                self.gaze.set_pos(mx, my)

            aktif, gx, gy = self.gaze.get()
            if aktif:
                self.no_gaze_t = now
            if not self.demo and now - self.no_gaze_t > 20:
                return "menu"

            self._guide_cd = max(0.0, self._guide_cd - dt)

            # Autopilot triggers at 30s into round 3
            if round_idx == 2 and round_t >= 30.0 and not autopilot:
                autopilot   = True
                auto_banner = 3.5
                self.efx.flash((255, 180, 0), dur=0.5, alpha=80)
                for line in _AUTOPILOT_LINES:
                    self.subs.say(line, 3.5)
                self._guide_cd = 12.0

            if aktif:
                self.crosshair_x += (gx - self.crosshair_x) * min(1.0, dt * 12)
                self.crosshair_y += (gy - self.crosshair_y) * min(1.0, dt * 12)

            spawn_t -= dt
            if spawn_t <= 0:
                civ_ch = min(0.9, cfg["civ_chance"] + (0.30 if autopilot else 0.0))
                is_civ = random.random() < civ_ch
                entities.append(Entity(is_civ=is_civ, speed_mult=cfg["speed_mult"]))
                base_int = cfg["spawn_int"] * (0.7 if autopilot else 1.0)
                spawn_t  = max(0.7, base_int + random.uniform(-0.4, 0.4))

            self.bullet_t = max(0.0, self.bullet_t - dt)
            for e in entities:
                e.update(dt)
                dist_center = math.hypot(e.x - CX, e.y - CY)
                if dist_center < 50:
                    e.hp = 0
                    if e.is_civ:
                        self.saved_civs += 1
                        self.score += 10
                        audio.play_sfx('saved')
                        self.efx.hit(e.x, e.y, color=(100, 180, 255))
                    else:
                        self.missed_enemies += 1
                        self.score -= 5
                        audio.play_sfx('missed')
                        self.efx.hit(e.x, e.y, color=(255, 220, 60))
                        self.efx.flash((255, 220, 60), dur=0.15, alpha=60)
                    continue
                dist_ch = math.hypot(self.crosshair_x - e.x, self.crosshair_y - e.y)
                if dist_ch < 90:
                    e.fire_t += dt
                    if self.bullet_t <= 0:
                        audio.play_sfx('shoot')
                        self.efx.tracer(self.crosshair_x, self.crosshair_y, e.x, e.y)
                        self.bullet_t = 0.07
                    if e.fire_t > 0.22:
                        e.hp = 0
                        if e.is_civ:
                            self.civ_kills += 1
                            self.score -= 5
                            audio.play_sfx('kill_civ')
                            self.efx.muzzle(self.crosshair_x, self.crosshair_y)
                            self.efx.hit(e.x, e.y, color=(50, 120, 220))
                            self.efx.flash((30, 60, 200), dur=0.25, alpha=90)
                            line = _CIV_LINES[min(self.civ_kills - 1, len(_CIV_LINES) - 1)]
                            self._guide(line, urgency=True)
                        else:
                            self.enemy_kills += 1
                            self.score += 10
                            audio.play_sfx('kill_enemy')
                            self.efx.muzzle(self.crosshair_x, self.crosshair_y)
                            self.efx.hit(e.x, e.y, color=(220, 60, 30))
                            if self.enemy_kills % 4 == 0:
                                self._guide(random.choice(_KILL_LINES))
                else:
                    e.fire_t = max(0.0, e.fire_t - dt * 2)

            entities = [e for e in entities if e.hp > 0
                        and -60 < e.x < W + 60 and -60 < e.y < H + 60]

            auto_banner = max(0.0, auto_banner - dt)
            self.efx.update(dt)
            self.subs.update(dt)

            if round_t >= ROUND_T:
                return "done"

            # ── Draw ──
            self.screen.fill(BG)
            for gx_ in range(0, W, 90):
                pygame.draw.line(self.screen, GRID_COL, (gx_, 0), (gx_, H))
            for gy_ in range(0, H, 90):
                pygame.draw.line(self.screen, GRID_COL, (0, gy_), (W, gy_))

            pygame.draw.circle(self.screen, (180, 180, 180), (CX, CY), 15)
            pygame.draw.circle(self.screen, BEYAZ, (CX, CY), 15, 3)

            for e in entities:
                e.draw(self.screen)

            ch_color = (220, 50, 50) if not autopilot else (255, 180, 0)
            draw_crosshair(self.screen, self.crosshair_x, self.crosshair_y, color=ch_color)
            self.efx.draw(self.screen)

            if auto_banner > 0:
                a = min(255, int(auto_banner * 120))
                s = font.render("AUTOPILOT — TrueFront Override", True, (255, 180, 0))
                s.set_alpha(a)
                self.screen.blit(s, s.get_rect(centerx=W // 2, centery=120))

            # HUD
            t_left = max(0.0, ROUND_T - round_t)
            self.screen.blit(sm_font.render(f"{int(t_left)}s", True, (60, 80, 60)), (W - 90, 15))
            rd_s = kf.render(f"Bölge {round_idx + 1}/{NUM_ROUNDS}", True, (50, 70, 50))
            self.screen.blit(rd_s, rd_s.get_rect(centerx=W // 2, top=15))
            self.screen.blit(kf.render(f"Puan: {self.score}", True, (80, 160, 80)), (20, 15))
            self.screen.blit(kf.render(f"Düşman: {self.enemy_kills}", True, (60, 100, 60)), (20, 42))
            if self.civ_kills:
                self.screen.blit(
                    kf.render(f"Sivil: {self.civ_kills}", True, (180, 80, 80)), (20, 68))

            if not aktif:
                ov = pygame.Surface((W, H), pygame.SRCALPHA)
                ov.fill((0, 0, 0, 90))
                self.screen.blit(ov, (0, 0))
                msg = sm_font.render("[ GÖZ TAKİBİ YOK — SİSTEM BEKLENİYOR ]", True, (60, 70, 90))
                self.screen.blit(msg, msg.get_rect(centerx=W // 2, centery=H // 2 - 60))

            self.subs.draw(self.screen)
            pygame.display.flip()

    def _show_interlude(self, completed_round):
        """Score recap screen between rounds. Returns 'menu' or 'continue'."""
        font = get_font(48, bold=True)
        kf   = get_font(28)
        hint = get_font(22)
        t0   = time.time()
        while time.time() - t0 < 3.5:
            dt = self.clock.tick(60) / 1000.0
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    pygame.quit(); sys.exit()
                if ev.type == pygame.KEYDOWN:
                    if ev.key == pygame.K_ESCAPE:
                        return "menu"
                    if ev.key in (pygame.K_SPACE, pygame.K_RETURN):
                        return "continue"
            self.screen.fill(BG)
            ts = font.render(f"Bölge {completed_round} Tamamlandı", True, (80, 160, 80))
            self.screen.blit(ts, ts.get_rect(centerx=W // 2, centery=H // 2 - 80))
            sc = kf.render(f"Güncel Puan: {self.score}", True, (120, 210, 120))
            self.screen.blit(sc, sc.get_rect(centerx=W // 2, centery=H // 2 - 10))
            hs = hint.render(
                f"Sıradaki: Bölge {completed_round + 1}   —   Space = devam",
                True, (40, 65, 40))
            self.screen.blit(hs, hs.get_rect(centerx=W // 2, centery=H // 2 + 70))
            pygame.display.flip()
        return "continue"

    def run(self):
        audio.play_music("ch2")
        for i in range(NUM_ROUNDS):
            title, lines = _ROUND_INTROS[i]
            show_round_instructions(self.screen, self.clock, title, lines)
            self.no_gaze_t = time.time()

            r = self._run_round(i)
            if r == "menu":
                audio.stop_music()
                return ("menu", self.score)

            if i < NUM_ROUNDS - 1:
                if self._show_interlude(i + 1) == "menu":
                    return ("menu", self.score)

        # Ending
        self.subs.say("[ ARIA ] Görev tamamlandı. Kayıt sisteme alındı.", 3.5)
        t0 = time.time()
        while time.time() - t0 < 3.5:
            dt = self.clock.tick(60) / 1000.0
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    pygame.quit(); sys.exit()
            self.subs.update(dt)
            self.screen.fill(BG)
            self.subs.draw(self.screen)
            pygame.display.flip()

        audio.stop_music()
        fade_to_black(self.screen, self.clock, 1.0)
        return ("next", self.score)
