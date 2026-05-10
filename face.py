#!/usr/bin/env python3
"""
face.py — Göz takipli etkileşimli robot yüzü
Kullanım:
  python face.py                          # EyeTribe ile
  python face.py --demo                   # Fare ile (EyeTribe gerekmez)
  python face.py --robot-ip 192.168.X.X  # Robot ile
"""
import pygame, socket, json, threading, time, math, sys, argparse

# ── Konfigürasyon ─────────────────────────────────────────────────
W, H         = 1280, 720
ET_HOST      = "localhost"
ET_PORT      = 6555
ROB_PORT     = 9999
CX, CY       = W // 2, H // 2
YUZ_R        = 220      # Yüz yarıçapı
GAZE_R       = 230      # Gaze algılama bölgesi
TEMAS_SURE   = 3.0      # Selamlama için göz teması süresi
SOGUMA       = 15.0     # Selamlamalar arası bekleme
UYKU_ESIK    = 10.0     # Gaze yoksa uykuya geçiş süresi
UZGUN_ESIK   = 5.0      # Yüzden uzak bakış → üzgün
GECIS        = 0.25     # İfade geçiş süresi (saniye)
HAREKET_ESIK = 280      # Ani sıçrama eşiği (piksel)

SIYAH = (0, 0, 0);   BEYAZ = (255, 255, 255)
IRIS  = (100, 180, 255);  GRI = (50, 50, 60)

# ── İfade parametreleri ───────────────────────────────────────────
IFADE = {
    "sleepy":    dict(eye_open=0.08, squint=0.0, brow_h=-0.1, smile= 0.0, mouth_o=0.0, eye_r=0.9),
    "curious":   dict(eye_open=1.0,  squint=0.0, brow_h= 0.8, smile= 0.0, mouth_o=0.0, eye_r=1.2),
    "happy":     dict(eye_open=0.5,  squint=1.0, brow_h= 0.2, smile= 1.0, mouth_o=0.0, eye_r=1.0),
    "surprised": dict(eye_open=1.0,  squint=0.0, brow_h= 1.0, smile= 0.0, mouth_o=1.0, eye_r=1.4),
    "sad":       dict(eye_open=0.85, squint=0.0, brow_h=-0.8, smile=-1.0, mouth_o=0.0, eye_r=0.9),
}

def lerp(a, b, t): return a + (b - a) * t
def lerpd(a, b, t): return {k: lerp(a[k], b[k], t) for k in a}

# ── EyeTribe okuyucu (arka plan thread'i) ─────────────────────────
class Gaze(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True)
        self.aktif = False
        self.x, self.y = W / 2, H / 2
        self._lock = threading.Lock()

    def run(self):
        while True:
            try:    self._oku()
            except: time.sleep(2)   # Bağlantı kopunca yeniden dene

    def _oku(self):
        s = socket.create_connection((ET_HOST, ET_PORT), timeout=5)
        # EyeTribe push modunu aç — sunucu artık sürekli veri gönderir
        s.sendall((json.dumps({"category": "tracker", "request": "set",
                   "values": {"push": True, "version": 2}}) + "\r\n").encode())
        buf = ""
        while True:
            data = s.recv(4096).decode("utf-8", errors="ignore")
            if not data: break
            buf += data
            while "\n" in buf:
                line, buf = buf.split("\n", 1)
                try:
                    f   = json.loads(line).get("values", {}).get("frame", {})
                    avg = f.get("avg", {})
                    ok  = bool(f.get("state", 0) & 0x1) and "x" in avg
                    with self._lock:
                        self.aktif = ok
                        if ok: self.x, self.y = avg["x"], avg["y"]
                except: pass

    def get(self):
        with self._lock: return self.aktif, self.x, self.y

# ── Robot komut gönderici ─────────────────────────────────────────
def gonder(ip, komut):
    try:
        s = socket.create_connection((ip, ROB_PORT), timeout=2)
        s.sendall(komut.encode()); s.close()
    except Exception as e:
        print(f"Robot bağlantı hatası: {e}")

# ── Çizim ─────────────────────────────────────────────────────────
def ciz_goz(surf, cx, cy, br, p, pox, poy):
    r  = int(br * p["eye_r"])
    eo = p["eye_open"]
    if eo < 0.15:                                   # uykulu — kapalı çizgi
        pygame.draw.line(surf, BEYAZ, (cx - r, cy), (cx + r, cy), 4); return
    if p["squint"] > 0.5:                           # mutlu — kıvrık yay
        pygame.draw.arc(surf, BEYAZ, (cx-r, cy-r//2, r*2, r), 0, math.pi, 6); return
    yh = max(4, int(r * eo))
    pygame.draw.ellipse(surf, BEYAZ, (cx-r, cy-yh, r*2, yh*2))
    ir = max(4, int(r * 0.52 * eo))
    px = cx + int(pox * r * 0.28)
    py = cy + int(poy * yh * 0.28)
    pygame.draw.circle(surf, IRIS,           (px, py), ir)
    pygame.draw.circle(surf, (10, 10, 30),   (px, py), max(2, ir // 2))
    pygame.draw.circle(surf, BEYAZ,          (px - ir//3, py - ir//3), max(1, ir//5))

def ciz_kas(surf, cx, cy, br, bh, sol):
    ky = cy - int(br * 0.82) - int(bh * 18)
    eg = int(bh * 12)
    kw = int(br * 0.6)
    p1, p2 = ((cx-kw, ky+eg), (cx+kw, ky-eg)) if sol else ((cx-kw, ky-eg), (cx+kw, ky+eg))
    pygame.draw.line(surf, BEYAZ, p1, p2, 5)

def ciz_agiz(surf, cx, cy, r, smile, mo):
    ay = cy + int(r * 0.52)
    aw = int(r * 0.52)
    if mo > 0.5:                                    # şaşkın — "O"
        or_ = int(r * 0.18)
        pygame.draw.circle(surf, GRI,   (cx, ay), or_)
        pygame.draw.circle(surf, BEYAZ, (cx, ay), or_, 3); return
    ah   = max(2, int(abs(smile) * r * 0.22))
    rect = (cx - aw, ay - ah, aw * 2, ah * 2)
    if   smile >  0.1: pygame.draw.arc(surf, BEYAZ, rect, math.pi,   2*math.pi, 4)
    elif smile < -0.1: pygame.draw.arc(surf, BEYAZ, rect, 0,          math.pi,  4)
    else:              pygame.draw.line(surf, BEYAZ, (cx-aw, ay), (cx+aw, ay), 4)

def ciz_yuz(surf, p, pox, poy):
    br = int(YUZ_R * 0.28)
    gd = int(YUZ_R * 0.44)
    ey = CY - int(YUZ_R * 0.08)
    pygame.draw.circle(surf, (18, 18, 28), (CX, CY), YUZ_R)
    for dx, sol in [(-gd, True), (gd, False)]:
        ciz_goz(surf, CX+dx, ey, br, p, pox, poy)
        ciz_kas(surf, CX+dx, ey, br, p["brow_h"], sol)
    ciz_agiz(surf, CX, CY, YUZ_R, p["smile"], p["mouth_o"])

# ── Ana döngü ─────────────────────────────────────────────────────
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--robot-ip", default=None)
    ap.add_argument("--demo", action="store_true", help="Fare ile demo modu")
    args      = ap.parse_args()
    robot_ip  = args.robot_ip
    demo_modu = args.demo

    pygame.init()
    ekran = pygame.display.set_mode((W, H))
    pygame.display.set_caption("Robot Yüz" + (" [DEMO]" if demo_modu else ""))
    clk  = pygame.time.Clock()
    font = pygame.font.SysFont(None, 26)

    if demo_modu:
        print("Demo modu — fare gaze yerine geçer, sol tık ifadeyi değiştirir")
    else:
        gaze = Gaze(); gaze.start()
        print("EyeTribe bekleniyor...")
    print("Robot:", robot_ip or "bağlı değil")

    # Demo modunda sol tıkla ifade döngüsü
    IFADE_SIRASI = ["curious", "happy", "surprised", "sad", "sleepy"]
    demo_idx = 0

    cur_p     = dict(IFADE["sleepy"])
    hedef     = "sleepy"
    gt        = 1.0
    son_gaze  = time.time()
    prev_x = prev_y = W / 2
    pox = poy = 0.0

    yuzde_bas = None    # Yüze bakma başlangıcı
    yuzde_dis = None    # Yüzden ayrılma başlangıcı
    selamlama = -999.0
    ani_t     = 0.0

    def degistir(yeni):
        nonlocal hedef, gt
        if yeni != hedef: hedef = yeni; gt = 0.0

    while True:
        dt  = clk.tick(60) / 1000.0
        now = time.time()

        for ev in pygame.event.get():
            if ev.type == pygame.QUIT or (ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE):
                pygame.quit(); sys.exit()
            # Demo modunda sol tık → ifadeyi döndür
            if demo_modu and ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                demo_idx = (demo_idx + 1) % len(IFADE_SIRASI)
                degistir(IFADE_SIRASI[demo_idx])

        # Gaze kaynağı: EyeTribe veya fare
        if demo_modu:
            mx, my = pygame.mouse.get_pos()
            aktif, gx, gy = True, float(mx), float(my)
        else:
            aktif, gx, gy = gaze.get()

        if aktif:
            if abs(gx - prev_x) + abs(gy - prev_y) > HAREKET_ESIK:
                ani_t = now
            prev_x, prev_y = gx, gy
            son_gaze = now

        yuzde = aktif and math.hypot(gx - CX, gy - CY) < GAZE_R

        if aktif:
            pox = lerp(pox, max(-1.0, min(1.0, (gx - CX) / (W / 2))), min(1.0, dt * 7))
            poy = lerp(poy, max(-1.0, min(1.0, (gy - CY) / (H / 2))), min(1.0, dt * 7))

        # ── Durum makinesi ────────────────────────────────────────
        no_gaze = now - son_gaze

        if now - ani_t < 0.7:
            degistir("surprised")
        elif no_gaze > UYKU_ESIK:
            degistir("sleepy"); yuzde_bas = yuzde_dis = None
        elif yuzde:
            degistir("happy")
            if yuzde_bas is None: yuzde_bas = now
            yuzde_dis = None
        elif aktif:
            if yuzde_bas is not None and yuzde_dis is None: yuzde_dis = now
            yuzde_bas = None
            uzakta = (now - yuzde_dis) if yuzde_dis else 0
            degistir("sad" if uzakta > UZGUN_ESIK else "curious")
        else:
            degistir("curious")

        # ── Selamlama tetikleyici ─────────────────────────────────
        temas = (now - yuzde_bas) if yuzde_bas else 0
        if temas >= TEMAS_SURE and (now - selamlama) > SOGUMA and robot_ip:
            print(f"Selamlama tetiklendi — {temas:.1f}s temas")
            selamlama = now; yuzde_bas = now
            threading.Thread(target=gonder, args=(robot_ip, "greet"), daemon=True).start()

        # ── Animasyon geçişi ──────────────────────────────────────
        gt    = min(1.0, gt + dt / GECIS)
        cur_p = lerpd(cur_p, IFADE[hedef], gt)

        # ── Çizim ────────────────────────────────────────────────
        ekran.fill(SIYAH)
        ciz_yuz(ekran, cur_p, pox, poy)
        mod_yazi = "DEMO (fare)" if demo_modu else "EyeTribe"
        ekran.blit(font.render(f"{mod_yazi}  |  {hedef}  |  temas: {temas:.1f}s", True, GRI), (10, 10))
        pygame.display.flip()

if __name__ == "__main__":
    main()
