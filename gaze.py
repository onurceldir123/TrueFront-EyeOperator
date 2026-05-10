import socket, json, threading, time

W, H = 1920, 1080

class Gaze(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True)
        self.aktif   = False
        self.x, self.y = W / 2, H / 2
        self._lock   = threading.Lock()
        self._paused = False
        self._sock   = None

    def pause(self):
        """Kalibrasyon için bağlantıyı geçici olarak kes."""
        self._paused = True
        s = self._sock
        if s:
            try: s.close()
            except: pass

    def resume(self):
        """Kalibrasyon bittikten sonra yeniden bağlan."""
        self._paused = False

    def run(self):
        while True:
            if self._paused:
                time.sleep(0.2)
                continue
            try:
                self._connect()
            except:
                time.sleep(2)

    def _connect(self):
        s = socket.create_connection(("localhost", 6555), timeout=5)
        self._sock = s
        s.sendall((json.dumps({
            "category": "tracker", "request": "set",
            "values": {"push": True, "version": 2}
        }) + "\r\n").encode())
        buf = ""
        while True:
            chunk = s.recv(4096).decode("utf-8", errors="ignore")
            if not chunk:
                break
            buf += chunk
            while "\n" in buf:
                line, buf = buf.split("\n", 1)
                try:
                    f   = json.loads(line).get("values", {}).get("frame", {})
                    avg = f.get("avg", {})
                    ok  = bool(f.get("state", 0) & 0x1) and "x" in avg
                    with self._lock:
                        self.aktif = ok
                        if ok:
                            self.x, self.y = avg["x"], avg["y"]
                except:
                    pass
        self._sock = None

    def set_pos(self, x, y, aktif=True):
        with self._lock:
            self.x, self.y = float(x), float(y)
            self.aktif = aktif

    def get(self):
        with self._lock:
            return self.aktif, self.x, self.y
