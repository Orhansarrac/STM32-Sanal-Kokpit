import threading
import time
import serial
import serial.tools.list_ports


class STM32Bridge:
    def __init__(self, baudrate=115200):
        self.baudrate = baudrate
        self.ser = None
        self.port_name = None
        self.connected = False
        self.running = True
        self.lock = threading.Lock()

        # STM32'den gelen son durum bilgileri
        self.stm_speed = 0
        self.stm_mode = "MAN"   # MAN, AUTO, LIMIT
        self.last_rx_time = 0.0

        self.thread = threading.Thread(target=self._worker, daemon=True)
        self.thread.start()

    def _find_stm32_port(self):
        ports = serial.tools.list_ports.comports()
        for p in ports:
            desc = (p.description or "").upper()
            manu = (p.manufacturer or "").upper()
            if "STM" in desc or "STLINK" in desc or "STM" in manu:
                return p.device
        return None

    def _connect(self):
        port = self._find_stm32_port()
        if not port:
            return False
        try:
            self.ser = serial.Serial(port, self.baudrate, timeout=0.2)
            self.port_name = port
            self.connected = True
            self.last_rx_time = time.time()
            return True
        except Exception:
            self.ser = None
            self.connected = False
            return False

    def _disconnect(self):
        self.connected = False
        self.port_name = None
        if self.ser:
            try:
                self.ser.close()
            except Exception:
                pass
            self.ser = None

    def _worker(self):
        last_ping = 0.0
        while self.running:
            if not self.connected:
                self._connect()
                time.sleep(0.5)
                continue

            try:
                now = time.time()
                # Her 0.3 saniyede bir PING atarak kablo takili mi kontrol et
                if now - last_ping > 0.3:
                    with self.lock:
                        if self.ser and self.ser.is_open:
                            self.ser.write(b"PING\n")
                    last_ping = now

                # Gelen verileri oku
                if self.ser and self.ser.in_waiting > 0:
                    line = self.ser.readline().decode("utf-8", errors="ignore").strip()
                    if line:
                     print("STM32 GELEN:", line)
                     self.last_rx_time = time.time()
                     self._parse_line(line)

                # 1.5 saniye cevap gelmezse baglanti kopmus say
                if time.time() - self.last_rx_time > 1.5:
                    self._disconnect()

                time.sleep(0.03)
            except Exception:
                # USB cekildiginde buraya duser ve aninda kesilir
                self._disconnect()

    def _parse_line(self, line):
        if line.startswith("OK:"):
            self.stm_mode = line.split(":", 1)[1].strip()
        elif line.startswith("RES:"):
            payload = line.split(":", 1)[1].strip()
            parts = payload.split(",")
            if len(parts) == 2:
                try:
                    self.stm_speed = int(parts[0])
                except ValueError:
                    pass
                self.stm_mode = parts[1].strip()

    def send_command(self, speed, direction):
        if not self.connected or not self.ser:
            return
        try:
            msg = f"CMD:{int(speed)},{direction}\n".encode("utf-8")
            with self.lock:
                if self.ser and self.ser.is_open:
                    self.ser.write(msg)
        except Exception:
            self._disconnect()

    def stop(self):
        self.running = False
        self._disconnect()