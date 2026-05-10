#!/usr/bin/env python3
"""
TrueFront: Eye of the Operator
  python main.py           # EyeTribe gaze tracking
  python main.py --demo    # Mouse as gaze
  python main.py --chapter 1   # Jump to Ch2 (Amazon)
  python main.py --chapter 2   # Jump to Ch3 (Kizin Cagrisi)
"""
import pygame, sys, time, math, random, argparse
from gaze import Gaze
from npc import NPC
from ui import (W, H, get_font, SubtitleBar,
                fade_to_black, fade_from_black,
                dwell_ring, BEYAZ, SIYAH, MAVI)
from calibrate import run_calibration
from chapters.ch2 import Chapter2
from chapters.ch3 import Chapter3
from scores import save_score, load_scores
import audio

CHAPTERS = [Chapter2, Chapter3]

# ── ARIA lines — (text, duration, expression, look_override) ────────
# look_override: None = random wander, (x,y) = lock gaze during this line
_DOWN = (W // 2, H + 320)   # below screen → NPC looks down
_ATTRACT_LINES = [
    ("Bu ekranı biri izliyor mu?",              4.5, "curious",    None),
    ("Buradayım. Bekliyorum.",                  3.5, "melancholy", None),
    ("Lütfen oturun, rahat olun.",              4.0, "curious",    _DOWN),
    ("Beni gören biri var mı?",                 4.0, "worried",    None),
    ("Kimse yok. Hep böyle.",                   3.5, "sad",        None),
    ("Sandalyeye oturursan seni görebilirim.",  4.5, "pensive",    _DOWN),
    ("Kaç kişi geçti önümden? Kaçı durdu?",     5.0, "pensive",    None),
    ("Bu ışıklar benim için mi yanıyor?",       4.5, "curious",    None),
    ("Bir gün biri durur diye bekliyorum.",      5.0, "melancholy", None),
    ("Lütfen. Bakın bana. Biraz.",              4.5, "sad",        None),
    ("Sizi görsem de görmesem de buradayım.",   5.0, "melancholy", None),
    ("Ekrana yakın otur, gözlerin görsün.",     4.0, "worried",    _DOWN),
    ("Ne zaman gelirsiniz?",                    4.0, "worried",    None),
    ("Bu... gerçek mi acaba?",                  4.0, "pensive",    None),
    ("Sesimi duyuyor musunuz?",                 4.0, "worried",    None),
    ("Belki hiç kimse gelmeyecek.",             4.5, "sad",        None),
    ("Yoruldum beklemekten.",                   3.5, "melancholy", None),
    ("...",                                      2.5, "sleepy",     None),
]

_ONBOARD = [
    ("Gözlerinizle hedefleri kontrol edeceksiniz.", 4.0),
    ("Bir hedefe bakın ve sabit tutun — ateş eder.", 4.0),
    ("Hazır olduğunuzda ENTER'a basın.",             3.0),
]

# Story context shown before each chapter (1-2 sentences, ARIA face visible)
_CH2_STORY = [
    ("Amazon ormanı, 2031.", 2.5),
    ("Siz bir drone operatörüsünüz. Hedefler sisteme göre belirlendi.", 4.5),
]
_CH3_STORY = [
    ("Görev bitmedi.", 2.0),
    ("Kızınız arıyor. Dikkat iki yerde olamaz.", 4.0),
]


# ── ARIA — main menu NPC ────────────────────────────────────────────
class ARIAMenu:
    """
    States: idle → sleep ↔ waking → react → onboard → ready
    """
    _LOOK_TARGETS = [
        (W // 2,       H // 2),
        (W // 4,       H // 2),
        (3 * W // 4,   H // 2),
        (W // 2,       H // 2 + 200),
        (W // 3,       H // 2 - 80),
        (2 * W // 3,   H // 2 + 120),
        (W // 2 + 220, H // 2 - 50),
    ]

    def __init__(self, demo_mode=False):
        self.npc          = NPC(W // 2, H // 2 - 40, radius=300, start="curious")
        self.npc.gecis    = 1.4
        self.subs         = SubtitleBar(size=58)
        self.state        = "idle"
        self.state_t      = 0.0
        self.look_target  = (W // 2, H // 2)
        self.look_t       = 0.0
        self.line_t       = 2.5
        self.line_idx     = 0
        self._reacted     = False
        self._expr_t      = 0.0   # used in onboard only

    # ── internal helpers ──

    def _go_react(self, gx, gy):
        if self._reacted:
            return
        self._reacted    = True
        self.state       = "react"
        self.state_t     = 0.0
        self.look_target = (int(gx), int(gy))
        self.npc.set_expression("surprised")
        self.subs.clear()
        self.subs.say("Oh! Merhaba!", 2.0)
        self.subs.say("Birisi var! Gözlerinizi görüyorum.", 3.0)

    def _go_onboard(self):
        self.state   = "onboard"
        self.state_t = 0.0
        self._expr_t = 0.0
        self.npc.set_expression("curious")
        for text, dur in _ONBOARD:
            self.subs.say(text, dur)

    def handle_key(self, key):
        return None

    def handle_click(self, x, y):
        return None

    def after_calib(self):
        """Call from main_menu after calibration finishes."""
        self.subs.clear()
        self.subs.say("Harika. Artık hazırsınız.", 3.0)
        self._go_onboard()

    # ── update ──

    def update(self, dt, aktif, gx, gy):
        self.state_t += dt
        self.subs.update(dt)

        if self.state == "idle":
            self.look_t -= dt
            if self.look_t <= 0:
                self.look_target = random.choice(self._LOOK_TARGETS)
                self.look_t      = random.uniform(2.5, 5.0)

            self.line_t -= dt
            if self.line_t <= 0 and self.subs.is_empty():
                text, dur, expr, look_ov = _ATTRACT_LINES[self.line_idx % len(_ATTRACT_LINES)]
                self.subs.say(text, dur)
                self.npc.set_expression(expr)
                if look_ov is not None:
                    self.look_target = look_ov
                    self.look_t = dur + 1.0   # hold down-look for the line
                self.line_idx += 1
                self.line_t = random.uniform(4.0, 8.0)

            if self.state_t > 30.0:
                self.state   = "sleep"
                self.state_t = 0.0
                self.npc.set_expression("sleepy")
                self.subs.say("*uyukluyor...*", 3.5)

            if aktif:
                self._go_react(gx, gy)

        elif self.state == "sleep":
            self.look_target = (W // 2, H // 2 + 210)
            self.line_t -= dt
            if self.line_t <= 0 and self.subs.is_empty():
                self.subs.say("zZz...", 3.0)
                self.line_t = 7.0
            if self.state_t > 14.0:
                self.state   = "waking"
                self.state_t = 0.0
                self.subs.say("*esneme*", 2.5)
            if aktif:
                self.subs.clear()
                self.subs.say("...Hm?!", 2.0)
                self.state   = "waking"
                self.state_t = 0.0

        elif self.state == "waking":
            self.npc.set_expression("sleepy" if self.state_t < 1.8 else "curious")
            if self.state_t > 3.2:
                if aktif:
                    self._go_react(gx, gy)
                else:
                    self.state   = "idle"
                    self.state_t = 0.0
                    self._expr_t = 0.0

        elif self.state == "react":
            if self.state_t > 1.2:
                self.npc.set_expression("happy")
            if aktif:
                self.look_target = (int(gx), int(gy))
            if self.state_t > 3.5:
                self._go_onboard()

        elif self.state == "onboard":
            if aktif:
                self.look_target = (int(gx), int(gy))
            self._expr_t -= dt
            if self._expr_t <= 0:
                self.npc.set_expression(random.choice(["curious", "happy"]))
                self._expr_t = random.uniform(3.5, 7.0)
            if self.subs.is_empty():
                self.state   = "ready"
                self.state_t = 0.0
                self.npc.set_expression("happy")
                self.line_t  = 14.0

        elif self.state == "ready":
            if aktif:
                self.look_target = (int(gx), int(gy))
            self.line_t -= dt
            if self.line_t <= 0 and self.subs.is_empty():
                self.subs.say("Hazır olduğunuzda ENTER'a basın.", 3.5)
                self.line_t = 16.0

        lx, ly = self.look_target
        self.npc.update(dt, lx, ly)
        return None

    @property
    def ready(self):
        return self.state == "ready"

    # ── draw ──

    def draw(self, screen):
        screen.fill((5, 6, 12))
        self.npc.draw(screen)

        if self.state == "sleep":
            for i, zc in enumerate(["z", "z", "Z"]):
                a  = int(180 * abs(math.sin(time.time() * 1.8 + i * 0.8)))
                zf = get_font(28 + i * 9, bold=True)
                zs = zf.render(zc, True, (130, 160, 210))
                zs.set_alpha(a)
                screen.blit(zs, (W // 2 + 170 + i * 24, H // 2 - 140 - i * 28))

        self.subs.draw(screen)


# ── Story bridge — ARIA face + 1-2 sentences ───────────────────────
def show_story_bridge(screen, clock, gaze, demo_mode, lines):
    """Show ARIA face while she narrates brief story context."""
    npc       = NPC(W // 2, H // 2 - 40, radius=280, start="curious")
    npc.gecis = 1.2
    subs      = SubtitleBar(size=52)

    for text, dur in lines:
        subs.say(text, dur)

    t           = 0.0
    end_t       = 0.0
    ended       = False
    look_target = (W // 2, H // 2)

    while True:
        dt = clock.tick(60) / 1000.0
        t += dt

        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                pygame.quit(); sys.exit()
            if ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_ESCAPE:              return "menu"
                if ev.key in (pygame.K_SPACE, pygame.K_RETURN): return "continue"

        if demo_mode:
            mx, my = pygame.mouse.get_pos()
            gaze.set_pos(mx, my)
        aktif, gx, gy = gaze.get()
        if aktif:
            look_target = (int(gx), int(gy))

        npc.update(dt, look_target[0], look_target[1])
        subs.update(dt)

        if subs.is_empty() and t > 1.5 and not ended:
            ended = True
        if ended:
            end_t += dt
            if end_t > 1.2:
                fade_to_black(screen, clock, 0.5)
                return "continue"

        screen.fill((4, 5, 10))
        npc.draw(screen)
        subs.draw(screen)

        sf = get_font(24)
        hint = sf.render("Space / Enter = devam   |   ESC = menü", True, (25, 35, 55))
        screen.blit(hint, hint.get_rect(centerx=W // 2, top=H - 46))

        if aktif:
            pygame.draw.circle(screen, MAVI, (int(gx), int(gy)), 10, 2)

        pygame.display.flip()


# ── Leaderboard helper ──────────────────────────────────────────────
def _draw_leaderboard(screen, scores):
    if not scores:
        return
    f  = get_font(20, bold=True)
    sf = get_font(19)
    x0 = W - 310
    y0 = 62
    screen.blit(f.render("EN YÜKSEK PUANLAR", True, (38, 55, 88)), (x0, y0))
    y0 += 30
    for i, (name, sc) in enumerate(scores[:8]):
        col = (140, 180, 255) if i == 0 else (62, 88, 128)
        row = sf.render(f"{i+1:2}. {name[:14]:<14}  {sc:>5}", True, col)
        screen.blit(row, (x0, y0 + i * 26))


# ── Player name input ───────────────────────────────────────────────
def ask_player_name(screen, clock, gaze, demo_mode):
    """ARIA asks player's name. Returns entered name string."""
    npc       = NPC(W // 2, H // 2 - 80, radius=240, start="curious")
    npc.gecis = 0.9
    subs      = SubtitleBar(size=52)
    subs.say("Merhaba! Adınız nedir?", 3.0)
    subs.say("Klavyeden yazın, Enter ile onaylayın.", 3.5)

    name  = ""
    blink = 0.0
    font  = get_font(42, bold=True)

    while True:
        dt    = clock.tick(60) / 1000.0
        blink = (blink + dt) % 1.0

        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                pygame.quit(); sys.exit()
            if ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_RETURN:
                    return name.strip() or "Anonim"
                elif ev.key == pygame.K_BACKSPACE:
                    name = name[:-1]
                elif ev.key == pygame.K_ESCAPE:
                    return "Anonim"
                elif len(name) < 20:
                    ch = ev.unicode
                    if ch and ch.isprintable():
                        name += ch

        if demo_mode:
            mx, my = pygame.mouse.get_pos()
            gaze.set_pos(mx, my)
        aktif, gx, gy = gaze.get()

        npc.update(dt, int(gx) if aktif else W // 2, int(gy) if aktif else H // 2)
        subs.update(dt)

        screen.fill((5, 6, 12))
        npc.draw(screen)
        subs.draw(screen)

        box_w, box_h = 520, 72
        box_x = W // 2 - box_w // 2
        box_y = H // 2 + 110
        pygame.draw.rect(screen, (15, 20, 36), (box_x, box_y, box_w, box_h), border_radius=8)
        pygame.draw.rect(screen, (55, 85, 145), (box_x, box_y, box_w, box_h), 2, border_radius=8)
        display = name + ("|" if blink < 0.5 else "")
        ns = font.render(display, True, BEYAZ)
        screen.blit(ns, ns.get_rect(midleft=(box_x + 18, box_y + box_h // 2)))

        if aktif:
            pygame.draw.circle(screen, MAVI, (int(gx), int(gy)), 10, 2)

        pygame.display.flip()


# ── Main menu ────────────────────────────────────────────────────────
def main_menu(screen, gaze, clock, demo_mode):
    """Returns 0 (start) or -1 (quit)."""
    aria   = ARIAMenu(demo_mode=demo_mode)
    scores = load_scores()
    audio.play_music("menu")

    while True:
        dt = clock.tick(60) / 1000.0

        result = None
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                return -1
            if ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_ESCAPE:
                    return -1
                if ev.key == pygame.K_k and not demo_mode:
                    gaze.pause()
                    time.sleep(0.35)
                    run_calibration(screen, clock)
                    gaze.resume()
                    aria.after_calib()
                if ev.key == pygame.K_RETURN:
                    if not demo_mode:
                        gaze.pause()
                        time.sleep(0.35)
                        run_calibration(screen, clock)
                        gaze.resume()
                        aria.after_calib()
                    return 0
                r = aria.handle_key(ev.key)
                if r:
                    result = r
            if ev.type == pygame.MOUSEBUTTONDOWN:
                r = aria.handle_click(*ev.pos)
                if r:
                    result = r

        if demo_mode:
            mx, my = pygame.mouse.get_pos()
            gaze.set_pos(mx, my)
        aktif, gx, gy = gaze.get()

        if result is None:
            result = aria.update(dt, aktif, gx, gy)

        # ARIA requested calibration via dwell
        if result == "calib" and not demo_mode:
            gaze.pause()
            time.sleep(0.35)
            run_calibration(screen, clock)
            gaze.resume()
            aria.after_calib()

        aria.draw(screen)
        _draw_leaderboard(screen, scores)

        # Title
        tf = get_font(34, bold=True)
        ts = tf.render("TRUEFRONT: EYE OF THE OPERATOR", True, (28, 42, 70))
        screen.blit(ts, ts.get_rect(centerx=W // 2, top=22))

        # ENTER hint
        if aria.ready:
            a  = int(200 + 55 * math.sin(time.time() * 3.0))
            ef = get_font(46, bold=True)
            es = ef.render("ENTER — Başla", True, (90, 150, 240))
            es.set_alpha(a)
            screen.blit(es, es.get_rect(centerx=W // 2, top=H - 185))
        else:
            ef = get_font(38)
            es = ef.render("ENTER — Başla", True, (28, 42, 68))
            screen.blit(es, es.get_rect(centerx=W // 2, top=H - 185))

        sf = get_font(26)
        sh = sf.render("K — Kalibrasyon   |   ESC — Çıkış", True, (28, 40, 65))
        screen.blit(sh, sh.get_rect(centerx=W // 2, top=H - 130))

        if aktif:
            pygame.draw.circle(screen, MAVI, (int(gx), int(gy)), 10, 2)

        pygame.display.flip()


# ── Main ─────────────────────────────────────────────────────────────
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo",    action="store_true")
    ap.add_argument("--chapter", type=int, default=None,
                    help="1=Amazon  2=Kizin Cagrisi")
    args      = ap.parse_args()
    demo_mode = args.demo
    start_ch  = (args.chapter - 1) if args.chapter else None

    pygame.init()
    audio.init()
    screen = pygame.display.set_mode((W, H))
    pygame.display.set_caption("TrueFront: Eye of the Operator")
    pygame.mouse.set_visible(demo_mode)
    clock = pygame.time.Clock()

    gaze = Gaze()
    if not demo_mode:
        gaze.start()
        print("EyeTribe bekleniyor.  K = kalibrasyon  |  --demo = fare")
    else:
        print("Demo modu: fare gaze yerine gecerli.")

    def _black(s): s.fill(SIYAH)

    while True:
        # ── Menu ──
        if start_ch is None:
            if main_menu(screen, gaze, clock, demo_mode) == -1:
                break

        player_name = ask_player_name(screen, clock, gaze, demo_mode)
        ch2_score   = 0
        ch          = start_ch if start_ch is not None else 0
        start_ch    = None

        # ── Ch2 story intro + gameplay ──
        if ch == 0:
            if show_story_bridge(screen, clock, gaze, demo_mode, _CH2_STORY) == "menu":
                continue

            ch2 = Chapter2(screen, gaze, clock, demo_mode)
            fade_from_black(screen, _black, clock, 0.6)
            r2, ch2_score = ch2.run()
            fade_to_black(screen, clock, 0.8)

            if r2 != "next":
                save_score(player_name, ch2_score)
                continue

            ch = 1                # fall through to Ch3

        # ── Ch3 story intro + gameplay ──
        if ch == 1:
            if show_story_bridge(screen, clock, gaze, demo_mode, _CH3_STORY) == "menu":
                save_score(player_name, ch2_score)
                continue

            ch3 = Chapter3(screen, gaze, clock, demo_mode)
            fade_from_black(screen, _black, clock, 0.6)
            r3, ch3_score = ch3.run()
            fade_to_black(screen, clock, 0.8)
            save_score(player_name, ch2_score + ch3_score)

    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()
