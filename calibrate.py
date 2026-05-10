"""
EyeTribe iki turlu kalibrasyon:
  Tur 1 — EyeTribe API kalibrasyonu (goz modeli ogrenir)
  Tur 2 — Dogrulama (imleç noktaya gidiyor mu? hata olcumu)
"""
import pygame, socket, json, time, math, sys, threading
from ui import W, H, get_font, SubtitleBar, BEYAZ, SIYAH, MAVI, KIRMIZI
from npc import NPC

ET_HOST = "localhost"
ET_PORT = 6555

CAL_POINTS = [
    (300,    225),    (W // 2, 225),    (W - 300, 225),
    (300,    H // 2), (W // 2, H // 2), (W - 300, H // 2),
    (300,    H - 225),(W // 2, H - 225),(W - 300, H - 225),
]

STABILIZE_T  = 0.6   # saniye — noktaya gozlerin oturmasi icin bekleme
COLLECT_T    = 1.2   # saniye — EyeTribe veri toplama
BETWEEN_T    = 0.25  # saniye — noktalar arasi gecis
CONFIRM_T    = 0.8   # saniye — Tur 2'de noktada kalmasi gereken sure
CONFIRM_R    = 130   # piksel — "noktada" sayilma yaricapi


# ── Paylasilan durum ─────────────────────────────────────────────

class _CalState:
    def __init__(self):
        self._lock    = threading.Lock()
        self.gx       = W / 2
        self.gy       = H / 2
        self.tracking = False
        self._resp_q  = []

    def update_frame(self, frame):
        avg = frame.get("avg", {})
        ok  = bool(frame.get("state", 0) & 0x1) and "x" in avg
        with self._lock:
            self.tracking = ok
            if ok:
                self.gx, self.gy = avg["x"], avg["y"]

    def push_response(self, obj):
        with self._lock:
            self._resp_q.append(obj)

    def pop_response(self, request_name, timeout=4.0):
        dead = time.time() + timeout
        while time.time() < dead:
            with self._lock:
                for i, obj in enumerate(self._resp_q):
                    if obj.get("category") == "calibration" and \
                       obj.get("request") == request_name:
                        self._resp_q.pop(i)
                        return obj
            time.sleep(0.02)
        return None

    def get_gaze(self):
        with self._lock:
            return self.tracking, self.gx, self.gy


# ── Arka plan okuyucu ────────────────────────────────────────────

def _reader(sock, state, stop_evt):
    buf = ""
    sock.settimeout(0.1)
    while not stop_evt.is_set():
        try:
            chunk = sock.recv(4096).decode("utf-8", errors="ignore")
            if chunk:
                buf += chunk
        except socket.timeout:
            pass
        except Exception:
            break
        while "\n" in buf:
            line, buf = buf.split("\n", 1)
            try:
                obj = json.loads(line)
                cat = obj.get("category", "")
                if cat == "tracker":
                    frame = obj.get("values", {}).get("frame", {})
                    if frame:
                        state.update_frame(frame)
                elif cat == "calibration":
                    state.push_response(obj)
            except Exception:
                pass


def _send(sock, obj):
    sock.sendall((json.dumps(obj) + "\r\n").encode())


# ── Cizim ────────────────────────────────────────────────────────

def _draw_bg(screen, subtitle=""):
    screen.fill((6, 7, 14))
    if subtitle:
        f = get_font(22)
        s = f.render(subtitle, True, (40, 50, 72))
        screen.blit(s, s.get_rect(centerx=W // 2, top=18))


def _aria_hint(screen, text):
    """ARIA guidance bar at the bottom of the calibration screen."""
    bar = pygame.Surface((W, 84), pygame.SRCALPHA)
    bar.fill((0, 0, 0, 175))
    screen.blit(bar, (0, H - 92))
    f = get_font(36)
    s = f.render(f"[ ARIA ]  {text}", True, (110, 160, 215))
    screen.blit(s, s.get_rect(centerx=W // 2, centery=H - 50))


def _draw_gaze_cursor(screen, state):
    tracking, gx, gy = state.get_gaze()
    x, y = int(gx), int(gy)
    if tracking:
        pygame.draw.circle(screen, (255, 80, 80),   (x, y), 12, 2)
        pygame.draw.line(screen,   (255, 80, 80),   (x - 22, y), (x + 22, y), 2)
        pygame.draw.line(screen,   (255, 80, 80),   (x, y - 22), (x, y + 22), 2)
        pygame.draw.circle(screen, (255, 160, 160), (x, y), 4)
    else:
        pygame.draw.circle(screen, (55, 45, 45), (x, y), 10, 1)
        pygame.draw.line(screen,   (55, 45, 45), (x - 14, y), (x + 14, y), 1)
        pygame.draw.line(screen,   (55, 45, 45), (x, y - 14), (x, y + 14), 1)
    return tracking


def _draw_tracking_status(screen, state, tiny):
    tracking, _, _ = state.get_gaze()
    col = (50, 200, 100) if tracking else (200, 60, 60)
    msg = "GÖZ TAKİBİ AKTİF" if tracking else "GÖZ TAKİBİ YOK"
    s   = tiny.render(msg, True, col)
    screen.blit(s, s.get_rect(centerx=W // 2, top=50))


def _dot_phase1(screen, x, y, progress, phase, now):
    """Tur 1: standart kalibrasyon noktasi."""
    outer_r, inner_r = 52, 22
    if phase == "wait":
        pulse = int(outer_r + 8 * math.sin(now * 6))
        pygame.draw.circle(screen, (40, 50, 80),   (x, y), pulse, 2)
        pygame.draw.circle(screen, (80, 120, 200), (x, y), inner_r)
        pygame.draw.circle(screen, BEYAZ,           (x, y), 4)
    elif phase == "collect":
        r = int(inner_r + (outer_r - inner_r) * (1 - progress))
        pygame.draw.circle(screen, (35, 38, 55), (x, y), outer_r + 8, 2)
        if progress > 0.01:
            end  = -math.pi / 2 + progress * 2 * math.pi
            rect = (x - outer_r, y - outer_r, outer_r * 2, outer_r * 2)
            pygame.draw.arc(screen, (100, 220, 180), rect, -math.pi / 2, end, 5)
        pygame.draw.circle(screen, MAVI,  (x, y), max(6, r))
        pygame.draw.circle(screen, BEYAZ, (x, y), 4)
    elif phase == "done":
        pygame.draw.circle(screen, (50, 200, 110), (x, y), 18)
        pygame.draw.circle(screen, (30, 140, 70),  (x, y), 18, 2)


def _dot_phase2(screen, x, y, dwell_prog, confirmed, error_px=None):
    """Tur 2: dogrulama noktasi."""
    if confirmed:
        # Yesil cember + hata mesafesi
        pygame.draw.circle(screen, (50, 200, 110), (x, y), 30)
        pygame.draw.circle(screen, (30, 160, 80),  (x, y), 30, 3)
        if error_px is not None:
            f   = get_font(18)
            txt = f"{int(error_px)}px"
            col = (50, 220, 100) if error_px < 40 else ((220, 200, 50) if error_px < 80 else (220, 80, 80))
            s   = f.render(txt, True, col)
            screen.blit(s, s.get_rect(centerx=x, top=y + 26))
        return

    # Hedef halkalari
    pygame.draw.circle(screen, (60, 70, 100), (x, y), CONFIRM_R, 1)
    pygame.draw.circle(screen, (40, 50, 80),  (x, y), 28, 2)
    pygame.draw.circle(screen, (80, 120, 200),(x, y), 16)

    # Dwell ilerleme halki
    if dwell_prog > 0.01:
        end  = -math.pi / 2 + dwell_prog * 2 * math.pi
        rect = (x - CONFIRM_R, y - CONFIRM_R, CONFIRM_R * 2, CONFIRM_R * 2)
        pygame.draw.arc(screen, (100, 220, 180), rect, -math.pi / 2, end, 5)


def _quality_color(deg):
    if deg < 0.8:  return (50, 220, 100)
    if deg < 1.5:  return (220, 200, 50)
    return (220, 60, 60)


# ── ARIA kalibrasyon talimat ekrani ──────────────────────────────

def _show_aria_instructions(screen, clock):
    """ARIA face + spoken guidance lines before Phase 1 dots appear."""
    npc  = NPC(W // 2, H // 2 - 60, radius=260, start="curious")
    subs = SubtitleBar(size=48)
    subs.say("Birazdan kalibrasyon noktaları görünecek.",  3.5)
    subs.say("Her noktanın tam ortasına bakın.",           3.0)
    subs.say("Gözlerinizi ayırmayın, başınızı oynatmayın.", 3.5)
    subs.say("Hazır olduğunuzda Space'e basın.",           2.8)

    t = 0.0
    while True:
        dt = clock.tick(60) / 1000.0
        t += dt
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT: pygame.quit(); sys.exit()
            if ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_ESCAPE: return
                if ev.key in (pygame.K_SPACE, pygame.K_RETURN): return
        npc.update(dt, W // 2, H // 2)
        subs.update(dt)
        screen.fill((5, 6, 12))
        npc.draw(screen)
        subs.draw(screen)
        sf   = get_font(22)
        hint = sf.render("Space / Enter = başla", True, (28, 40, 62))
        screen.blit(hint, hint.get_rect(centerx=W // 2, top=H - 46))
        pygame.display.flip()
        if subs.is_empty() and t > 2.0:
            return


# ── Tur 1: EyeTribe kalibrasyonu ────────────────────────────────

def _phase1(screen, clock, sock, state, font, sm_font, tiny):
    """
    EyeTribe API kalibrasyon komutlarini gonder.
    Donus: (ok, deg) veya None (iptal/hata)
    """
    _send(sock, {"category": "calibration", "request": "start",
                 "values": {"pointcount": len(CAL_POINTS)}})
    resp = state.pop_response("start", timeout=4)
    if resp is None or resp.get("statuscode") != 200:
        return None

    done_pts   = []
    cal_result = None

    for idx, (px, py) in enumerate(CAL_POINTS):
        sub = f"TUR 1 / 2  —  Kalibrasyon  —  Nokta {idx+1}/{len(CAL_POINTS)}  |  Esc: iptal"
        n   = len(CAL_POINTS)
        if idx == 0:
            wait_hint    = "Noktaya bakın. Gözlerinizi ayırmayın."
            collect_hint = "Sabit tutun — gözlerinizi kaçırmayın."
        elif idx < n // 2:
            wait_hint    = "Şimdi bu noktaya odaklanın."
            collect_hint = "Harika. Gözlerinizi ayırmayın."
        elif idx < n - 1:
            wait_hint    = "Az kaldı. Bu noktaya bakın."
            collect_hint = "Sabit... neredeyse bitti."
        else:
            wait_hint    = "Son nokta. Bakın lütfen."
            collect_hint = "Mükemmel. Sabit tutun."

        # Stabilizasyon
        t0 = time.time()
        while time.time() - t0 < STABILIZE_T:
            clock.tick(60)
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT: pygame.quit(); sys.exit()
                if ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE:
                    _send(sock, {"category": "calibration", "request": "abort"})
                    return None
            screen.fill((6, 7, 14))
            for (dx, dy) in done_pts:
                _dot_phase1(screen, dx, dy, 1.0, "done", time.time())
            _dot_phase1(screen, px, py, 0, "wait", time.time())
            pygame.display.flip()

        # Veri toplama
        _send(sock, {"category": "calibration", "request": "pointstart",
                     "values": {"x": px, "y": py}})
        t0 = time.time()
        while time.time() - t0 < COLLECT_T:
            clock.tick(60)
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT: pygame.quit(); sys.exit()
                if ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE:
                    _send(sock, {"category": "calibration", "request": "abort"})
                    return None
            prog = (time.time() - t0) / COLLECT_T
            screen.fill((6, 7, 14))
            for (dx, dy) in done_pts:
                _dot_phase1(screen, dx, dy, 1.0, "done", time.time())
            _dot_phase1(screen, px, py, prog, "collect", time.time())
            pygame.display.flip()

        _send(sock, {"category": "calibration", "request": "pointend"})
        resp = state.pop_response("pointend", timeout=3)
        done_pts.append((px, py))

        if idx == len(CAL_POINTS) - 1 and resp:
            cal_result = resp.get("values", {}).get("calibresult", {})

        # Noktalar arasi gecis
        t0 = time.time()
        while time.time() - t0 < BETWEEN_T:
            clock.tick(60)
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT: pygame.quit(); sys.exit()
            screen.fill((6, 7, 14))
            for (dx, dy) in done_pts:
                _dot_phase1(screen, dx, dy, 1.0, "done", time.time())
            pygame.display.flip()

    if cal_result:
        return bool(cal_result.get("result", False)), float(cal_result.get("deg", 99.0))
    return False, 99.0


# ── Tur 2: Dogrulama ─────────────────────────────────────────────

def _phase2(screen, clock, state, font, sm_font, tiny):
    """
    Her noktaya bak, imlecin gidip gitmedgini olc.
    Donus: ortalama piksel hatasi veya None (iptal)
    """
    errors      = []
    confirmed   = [False] * len(CAL_POINTS)
    dwell_times = [0.0]  * len(CAL_POINTS)
    min_dists   = [9999.0] * len(CAL_POINTS)  # dwell sirasindaki en kucuk hata
    errors_px   = [None] * len(CAL_POINTS)
    cur_idx     = 0

    while cur_idx < len(CAL_POINTS):
        dt = clock.tick(60) / 1000.0
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT: pygame.quit(); sys.exit()
            if ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE:
                return None

        tracking, gx, gy = state.get_gaze()
        px, py = CAL_POINTS[cur_idx]

        dist    = math.hypot(gx - px, gy - py) if tracking else 9999
        in_zone = dist < CONFIRM_R

        if in_zone:
            dwell_times[cur_idx] = min(CONFIRM_T, dwell_times[cur_idx] + dt)
            min_dists[cur_idx]   = min(min_dists[cur_idx], dist)
        else:
            dwell_times[cur_idx] = max(0.0, dwell_times[cur_idx] - dt * 0.5)
            min_dists[cur_idx]   = 9999.0  # zone disina cikinca sifirla

        if dwell_times[cur_idx] >= CONFIRM_T and not confirmed[cur_idx]:
            confirmed[cur_idx] = True
            errors_px[cur_idx] = min_dists[cur_idx]  # en iyi anliktaki hata
            errors.append(min_dists[cur_idx])
            cur_idx += 1

        # Cizim
        sub = f"TUR 2 / 2  —  Dogrulama  —  Nokta {cur_idx+1}/{len(CAL_POINTS)}  |  Esc: iptal"
        _draw_bg(screen, sub)
        _draw_tracking_status(screen, state, tiny)

        if in_zone:
            p2_hint = "Sabit tutun... biraz daha."
        elif cur_idx < len(CAL_POINTS) // 2:
            p2_hint = "Noktanın üzerine bakın. Gözlerinizi ayırmayın."
        else:
            p2_hint = "Bu noktaya bakın. İmleç yaklaştığında sabit tutun."

        for i, (qx, qy) in enumerate(CAL_POINTS):
            if confirmed[i]:
                _dot_phase2(screen, qx, qy, 1.0, True, errors_px[i])
            elif i == cur_idx:
                prog = dwell_times[i] / CONFIRM_T
                _dot_phase2(screen, qx, qy, prog, False)
            else:
                # Bekleyen noktalar soluk
                pygame.draw.circle(screen, (30, 35, 55), (qx, qy), 14, 1)

        _draw_gaze_cursor(screen, state)
        _aria_hint(screen, p2_hint)
        pygame.display.flip()

    avg_err = sum(errors) / len(errors) if errors else 9999
    return avg_err


# ── Ana akis ─────────────────────────────────────────────────────

def run_calibration(screen, clock):
    font    = get_font(33, bold=True)
    sm_font = get_font(24)
    tiny    = get_font(20)

    while True:
        # Baglanti + reader
        try:
            sock = socket.create_connection((ET_HOST, ET_PORT), timeout=3)
        except Exception:
            r = _no_server_screen(screen, clock, font, sm_font)
            if r is None: return False
            return False  # demo moduna gec

        state    = _CalState()
        stop_evt = threading.Event()
        t        = threading.Thread(target=_reader, args=(sock, state, stop_evt), daemon=True)

        # Push mode ac
        _send(sock, {"category": "tracker", "request": "set",
                     "values": {"push": True, "version": 2}})
        t.start()
        time.sleep(0.15)

        # TUR 1
        _show_aria_instructions(screen, clock)
        p1 = _phase1(screen, clock, sock, state, font, sm_font, tiny)

        if p1 is None:  # iptal
            stop_evt.set(); sock.close()
            return False

        cal_ok, cal_deg = p1

        # TUR 1 arasi banner
        _show_phase_banner(screen, clock, font, sm_font, 2)

        # TUR 2
        avg_err = _phase2(screen, clock, state, font, sm_font, tiny)

        if avg_err is None:  # iptal
            stop_evt.set(); sock.close()
            return False

        # Sonuc ekrani: gaze reader hala aktif — gozle secim yapilabilir
        action = _show_result(screen, clock, font, sm_font, tiny, cal_ok, cal_deg, avg_err, state)
        stop_evt.set()
        sock.close()

        if action == "proceed":
            return True
        elif action == "retry":
            continue
        else:
            return False


def _show_phase_banner(screen, clock, font, sm_font, phase_num):
    """Tur gecisi: 1.5 saniye banner goster."""
    if phase_num == 1:
        title = "TUR 1 — Kalibrasyon"
        desc  = "Her noktaya bakın, gözlerinizi ayırmayın. EyeTribe göz modelinizi öğrenecek."
    else:
        title = "TUR 2 — Doğrulama"
        desc  = "Aynı noktalar tekrar çıkacak. İmlecinizin noktaya gidip gitmediğini göreceğiz."

    t0 = time.time()
    while time.time() - t0 < 2.2:
        clock.tick(60)
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT: pygame.quit(); sys.exit()
            if ev.type == pygame.KEYDOWN and ev.key in (pygame.K_RETURN, pygame.K_SPACE):
                return
        screen.fill((6, 7, 14))
        num_s = get_font(90, bold=True).render(str(phase_num), True, (20, 30, 55))
        screen.blit(num_s, num_s.get_rect(centerx=W // 2, centery=H // 2 - 80))
        tt = font.render(title, True, (90, 160, 240))
        screen.blit(tt, tt.get_rect(centerx=W // 2, centery=H // 2 + 30))
        ds = sm_font.render(desc, True, (60, 75, 100))
        screen.blit(ds, ds.get_rect(centerx=W // 2, centery=H // 2 + 80))
        skip = get_font(20).render("Space / Enter = atla", True, (30, 38, 55))
        screen.blit(skip, skip.get_rect(centerx=W // 2, top=H - 50))
        pygame.display.flip()


def _no_server_screen(screen, clock, font, sm_font):
    while True:
        clock.tick(30)
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT: pygame.quit(); sys.exit()
            if ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_ESCAPE: return None
                if ev.key == pygame.K_RETURN: return False
        screen.fill((8, 6, 10))
        t  = font.render("EyeTribe sunucusuna baglanilamiyor", True, KIRMIZI)
        screen.blit(t, t.get_rect(centerx=W // 2, centery=H // 2 - 60))
        s  = sm_font.render("GazeServer.exe calistigindan emin olun.", True, (120, 80, 80))
        screen.blit(s, s.get_rect(centerx=W // 2, centery=H // 2))
        s2 = sm_font.render("Enter = demo moduna gec   |   Esc = cikis", True, (60, 50, 60))
        screen.blit(s2, s2.get_rect(centerx=W // 2, centery=H // 2 + 60))
        pygame.display.flip()


def _show_result(screen, clock, font, sm_font, tiny, cal_ok, cal_deg, avg_err_px, state):
    if avg_err_px < 40:
        title_col = (50, 220, 100)
        title_txt = "Kalibrasyon Başarılı"
        val_txt   = f"Doğrulama: {avg_err_px:.0f}px  —  Mükemmel"
        val_col   = (50, 220, 100)
    elif avg_err_px < 80:
        title_col = (220, 200, 50)
        title_txt = "Kalibrasyon Başarılı"
        val_txt   = f"Doğrulama: {avg_err_px:.0f}px  —  İyi"
        val_col   = (220, 200, 50)
    else:
        title_col = (220, 100, 60)
        title_txt = "Kalibrasyon Zayıf — Tekrar Önerili"
        val_txt   = f"Doğrulama: {avg_err_px:.0f}px  —  Zayıf"
        val_col   = (220, 100, 60)

    if cal_ok:
        api_txt = f"EyeTribe API: Başarılı ({cal_deg:.2f}°)"
        api_col = (60, 90, 60)
    else:
        api_txt = "EyeTribe API: Başarısız (doğrulama geçerliyse sorun değil)"
        api_col = (70, 65, 50)

    choices  = [("Devam Et", "proceed"), ("Tekrar Dene", "retry"), ("Atla (demo)", "skip")]
    btn_cols = [(30, 60, 40),            (30, 30, 70),             (60, 28, 28)]
    btn_w, btn_h, gap = 300, 96, 36
    total = len(choices) * btn_w + (len(choices) - 1) * gap
    x0    = W // 2 - total // 2
    btn_y = H // 2 + 160
    rects  = [pygame.Rect(x0 + i * (btn_w + gap), btn_y, btn_w, btn_h) for i in range(3)]

    DWELL = 1.8
    dwells = [0.0] * 3

    while True:
        dt = clock.tick(60) / 1000.0
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT: pygame.quit(); sys.exit()
            if ev.type == pygame.KEYDOWN:
                if ev.key in (pygame.K_RETURN, pygame.K_SPACE): return "proceed"
                if ev.key == pygame.K_r:                        return "retry"
                if ev.key == pygame.K_ESCAPE:                   return "skip"
            if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                for i, rect in enumerate(rects):
                    if rect.collidepoint(ev.pos):
                        return choices[i][1]

        tracking, gx, gy = state.get_gaze()

        for i, rect in enumerate(rects):
            gazing = tracking and rect.collidepoint(int(gx), int(gy))
            dwells[i] = min(DWELL, dwells[i] + dt) if gazing else max(0.0, dwells[i] - dt * 1.5)
            if dwells[i] >= DWELL:
                return choices[i][1]

        screen.fill((6, 7, 14))

        tt = font.render(title_txt, True, title_col)
        screen.blit(tt, tt.get_rect(centerx=W // 2, centery=H // 2 - 160))

        c2 = sm_font.render(val_txt, True, val_col)
        screen.blit(c2, c2.get_rect(centerx=W // 2, centery=H // 2 - 90))

        bar_w = 500
        bar_x = W // 2 - bar_w // 2
        bar_y = H // 2 - 50
        pygame.draw.rect(screen, (20, 24, 38), (bar_x, bar_y, bar_w, 16), border_radius=8)
        fill = int(bar_w * max(0, min(1, 1 - avg_err_px / 120)))
        pygame.draw.rect(screen, val_col, (bar_x, bar_y, fill, 16), border_radius=8)

        api_s = tiny.render(api_txt, True, api_col)
        screen.blit(api_s, api_s.get_rect(centerx=W // 2, top=H // 2 - 18))

        hint = tiny.render("Butona bakın (1.8s) veya Enter = devam   |   R = tekrar   |   Esc = atla",
                           True, (38, 48, 62))
        screen.blit(hint, hint.get_rect(centerx=W // 2, top=H // 2 + 50))

        for i, (label, _) in enumerate(choices):
            rect  = rects[i]
            prog  = dwells[i] / DWELL
            bg    = tuple(min(255, c + int(40 * prog)) for c in btn_cols[i])
            pygame.draw.rect(screen, bg, rect, border_radius=8)
            brd   = (100, 160, 120) if i == 0 else ((80, 80, 160) if i == 1 else (160, 80, 80))
            pygame.draw.rect(screen, brd if prog > 0.05 else (55, 65, 85), rect, 2, border_radius=8)
            lbl = sm_font.render(label, True, BEYAZ)
            screen.blit(lbl, lbl.get_rect(center=(rect.centerx, rect.centery - (8 if prog > 0.02 else 0))))
            if prog > 0.02:
                bar_fill = int((rect.w - 8) * prog)
                pygame.draw.rect(screen, brd, (rect.x + 4, rect.bottom - 8, bar_fill, 4), border_radius=2)

        # Gaze imleci
        if tracking:
            pygame.draw.circle(screen, (255, 80, 80),   (int(gx), int(gy)), 11, 2)
            pygame.draw.line(screen,   (255, 80, 80),   (int(gx) - 18, int(gy)), (int(gx) + 18, int(gy)), 2)
            pygame.draw.line(screen,   (255, 80, 80),   (int(gx), int(gy) - 18), (int(gx), int(gy) + 18), 2)
            pygame.draw.circle(screen, (255, 160, 160), (int(gx), int(gy)), 4)

        pygame.display.flip()
