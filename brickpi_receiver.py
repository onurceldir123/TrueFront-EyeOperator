# brickpi_receiver.py — RPi'da çalışır, TCP:9999 dinler
# Çalıştırma: sudo python3 brickpi_receiver.py
import socket, time, sys

try:
    import BrickPi3
    BP = BrickPi3.BrickPi3()
    BRICKPI_VAR = True
except Exception as e:
    print(f"BrickPi bağlanamadı: {e} — simülasyon modunda devam ediliyor")
    BRICKPI_VAR = False

# Motor portlarını robotuna göre ayarla
MOT_SOL = BrickPi3.BrickPi3.PORT_A if BRICKPI_VAR else None
MOT_SAG = BrickPi3.BrickPi3.PORT_D if BRICKPI_VAR else None
GUC = 60    # -100..100 arası güç — ters dönüyorsa -60 yap

def motor_guc(sol, sag):
    if not BRICKPI_VAR:
        print(f"  [sim] sol={sol} sag={sag}"); return
    BP.set_motor_power(MOT_SOL, sol)
    BP.set_motor_power(MOT_SAG, sag)

def dur():
    motor_guc(0, 0)

def ileri(sure=0.4):
    motor_guc(GUC, GUC); time.sleep(sure); dur()

def geri(sure=0.4):
    motor_guc(-GUC, -GUC); time.sleep(sure); dur()

def sarsilma():
    # Yerinde sağ-sol titreme
    motor_guc(GUC, -GUC); time.sleep(0.2)
    motor_guc(-GUC, GUC); time.sleep(0.2)
    dur()

def selamlama():
    # Kullanıcı 3 sn göz teması kurduğunda tetiklenir
    ileri(0.4); sarsilma(); geri(0.4)

KOMUTLAR = {
    "greet":   selamlama,
    "forward": lambda: ileri(0.4),
    "back":    lambda: geri(0.4),
    "wiggle":  sarsilma,
    "stop":    dur,
}

def main():
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("0.0.0.0", 9999))
    srv.listen(3)
    print("BrickPi alıcı hazır — port 9999")

    try:
        while True:
            conn, addr = srv.accept()
            with conn:
                data = conn.recv(32).decode().strip()
                print(f"Komut [{addr[0]}]: {data}")
                if data in KOMUTLAR:
                    KOMUTLAR[data]()
                else:
                    print(f"  Bilinmeyen komut: {data}")
    except KeyboardInterrupt:
        pass
    finally:
        dur()
        if BRICKPI_VAR: BP.reset_all()

if __name__ == "__main__":
    main()
