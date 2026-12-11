import time
import tkinter as tk
import customtkinter as ctk
import cv2
from PIL import Image

from camera_hand import HandTracker
from database import FlightDatabase
from serial_comm import STM32Bridge

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


class VirtualCockpitApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("STM32F401RE Sanal Drone Kokpiti")
        self.geometry("1120x700")
        self.resizable(False, False)

        self.stm = STM32Bridge()
        self.cam = HandTracker(0)
        self.db = FlightDatabase()

        # Sanal ucak konumu (radar 380x320)
        self.drone_x = 190.0
        self.drone_y = 160.0
        self.last_uart_send = 0.0
        self.last_db_auto_log = 0.0
        self.was_connected = False

        self._build_ui()
        self._refresh_db_table()
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.after(30, self._update_loop)

    def _build_ui(self):
        # Ust Durum Cubugu
        self.status_bar = ctk.CTkFrame(self, height=52, corner_radius=8)
        self.status_bar.pack(fill="x", padx=12, pady=(10, 6))

        self.status_label = ctk.CTkLabel(
            self.status_bar,
            text="STM32 ARANIYOR... Lutfen Nucleo-F401RE kartini USB ile baglayin",
            font=("Segoe UI", 15, "bold"),
            text_color="#FF5555",
        )
        self.status_label.pack(side="left", padx=16, pady=10)

        self.mode_badge = ctk.CTkLabel(
            self.status_bar,
            text="MOD: ---",
            font=("Segoe UI", 14, "bold"),
            text_color="#AAAAAA",
        )
        self.mode_badge.pack(side="right", padx=16)

        # Orta Alan (Sol: Kamera, Sag: Sanal Radar)
        middle = ctk.CTkFrame(self, fg_color="transparent")
        middle.pack(fill="both", expand=True, padx=12, pady=4)

        # Sol Kamera Paneli
        cam_frame = ctk.CTkFrame(middle, width=520, height=380)
        cam_frame.pack(side="left", fill="both", expand=True, padx=(0, 6))

        ctk.CTkLabel(cam_frame, text="KAMERA & EL ALGILAMA", font=("Segoe UI", 13, "bold")).pack(pady=6)
        self.cam_label = ctk.CTkLabel(cam_frame, text="Kamera baslatiliyor...")
        self.cam_label.pack(padx=10, pady=4)

        # Sag Radar & Telemetri Paneli
        radar_frame = ctk.CTkFrame(middle, width=520, height=380)
        radar_frame.pack(side="right", fill="both", expand=True, padx=(6, 0))

        ctk.CTkLabel(radar_frame, text="SANAL RADAR & KOKPIT", font=("Segoe UI", 13, "bold")).pack(pady=6)

        self.canvas = tk.Canvas(radar_frame, width=380, height=300, bg="#0B1320", highlightthickness=0)
        self.canvas.pack(pady=4)
        self._draw_radar_grid()

        self.telemetry_label = ctk.CTkLabel(
            radar_frame,
            text="STM32 Hiz: 0% | Yon: HOVER | Konum: (190, 160)",
            font=("Consolas", 13, "bold"),
        )
        self.telemetry_label.pack(pady=6)

        # Alt Panel: NoSQL Gecmis Kayitlari
        db_frame = ctk.CTkFrame(self, height=200)
        db_frame.pack(fill="x", padx=12, pady=(6, 12))

        db_header = ctk.CTkFrame(db_frame, fg_color="transparent")
        db_header.pack(fill="x", padx=10, pady=(6, 2))

        self.db_title = ctk.CTkLabel(db_header, text="NoSQL (TinyDB) Ucus Kayitlari", font=("Segoe UI", 13, "bold"))
        self.db_title.pack(side="left")

        ctk.CTkButton(db_header, text="Anlik Kayit Ekle", width=130, command=self._manual_log).pack(side="right", padx=4)
        ctk.CTkButton(db_header, text="Merkeze Don", width=110, command=self._reset_drone).pack(side="right", padx=4)

        self.db_textbox = ctk.CTkTextbox(db_frame, height=130, font=("Consolas", 12))
        self.db_textbox.pack(fill="x", padx=10, pady=(2, 8))
        self.db_textbox.configure(state="disabled")

    def _draw_radar_grid(self):
        self.canvas.delete("all")
        # Radar halkalari ve eksenler
        self.canvas.create_oval(40, 10, 340, 290, outline="#1C3554")
        self.canvas.create_oval(100, 65, 280, 235, outline="#1C3554")
        self.canvas.create_line(190, 0, 190, 300, fill="#1C3554", dash=(4, 4))
        self.canvas.create_line(0, 150, 380, 150, fill="#1C3554", dash=(4, 4))

    def _update_loop(self):
        frame, speed, direction, hand_found = self.cam.read_frame()
        now = time.time()

        # Baglanti degisimi kontrolu (Tak/Sok loglama)
        if self.stm.connected and not self.was_connected:
            self.db.add_log("STM32_BAGLANDI", 0, "NONE", self.stm.stm_mode, self.drone_x, self.drone_y)
            self._refresh_db_table()
            self.was_connected = True
        elif not self.stm.connected and self.was_connected:
            self.db.add_log("STM32_KOPTU", 0, "NONE", "OFFLINE", self.drone_x, self.drone_y)
            self._refresh_db_table()
            self.was_connected = False

        # Kamera goruntusunu arayuze bas
        if frame is not None:
            if not self.stm.connected:
                cv2.putText(frame, "STM32 YOK - SISTEM DURDURULDU", (20, 240), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (0, 0, 255), 2)
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            img = ctk.CTkImage(light_image=Image.fromarray(rgb), dark_image=Image.fromarray(rgb), size=(460, 310))
            self.cam_label.configure(image=img, text="")
            self.cam_label.image = img

        self._draw_radar_grid()

        if self.stm.connected:
            self.status_label.configure(
                text=f"STM32 BAGLI ({self.stm.port_name}) - SISTEM AKTIF",
                text_color="#2ECC71",
            )
            self.mode_badge.configure(
                text=f"MOD: {self.stm.stm_mode}",
                text_color="#F1C40F" if self.stm.stm_mode in ("AUTO", "LIMIT") else "#2ECC71",
            )

            # STM32'ye her 100ms'de bir komut gonder
            if now - self.last_uart_send > 0.1:
                self.stm.send_command(speed, direction)
                self.last_uart_send = now

            # STM32'den onaylanip donen guvenli hizi kullan
            active_spd = self.stm.stm_speed
            step = active_spd * 0.07

            if self.stm.stm_mode == "AUTO":
                # Otopilotta merkeze yavasca don
                self.drone_x += (190.0 - self.drone_x) * 0.05
                self.drone_y += (150.0 - self.drone_y) * 0.05
            elif hand_found and active_spd > 0:
                if direction == "LEFT":
                    self.drone_x -= step
                elif direction == "RIGHT":
                    self.drone_x += step
                elif direction == "UP":
                    self.drone_y -= step
                elif direction == "DOWN":
                    self.drone_y += step

            # Sinirlar icinde tut
            self.drone_x = max(20, min(360, self.drone_x))
            self.drone_y = max(20, min(280, self.drone_y))

            # Drone ikonunu ciz
            color = "#F39C12" if self.stm.stm_mode in ("AUTO", "LIMIT") else "#00FFAA"
            x, y = self.drone_x, self.drone_y
            self.canvas.create_oval(x - 10, y - 10, x + 10, y + 10, fill=color, outline="white", width=2)
            self.canvas.create_text(x, y - 18, text=f"{active_spd}%", fill="white", font=("Consolas", 10, "bold"))

            self.telemetry_label.configure(
                text=f"STM32 Hiz: {active_spd}% | Yon: {direction} | Konum: ({int(x)}, {int(y)})"
            )

            # 4 saniyede bir otomatik ucus telemetrisi kaydet
            if hand_found and now - self.last_db_auto_log > 4.0:
                self.db.add_log("TELEMETRI", active_spd, direction, self.stm.stm_mode, x, y)
                self._refresh_db_table()
                self.last_db_auto_log = now
        else:
            # STM32 SOKULDUGUNDE SISTEM KESILIR
            self.status_label.configure(
                text="STM32 BAGLANTISI KESILDI - SISTEM DURDURULDU!",
                text_color="#FF5555",
            )
            self.mode_badge.configure(text="MOD: OFFLINE", text_color="#FF5555")
            self.canvas.create_rectangle(30, 110, 350, 190, fill="#3A0D0D", outline="#FF5555", width=2)
            self.canvas.create_text(
                190, 150,
                text="DONANIM BAGLANTISI KOPTU\nSTM32F401RE TAKINIZ",
                fill="#FF7777",
                font=("Segoe UI", 12, "bold"),
                justify="center",
            )
            self.telemetry_label.configure(text="SISTEM KILITLI (STM32 BEKLENIYOR)")

        self.after(30, self._update_loop)

    def _manual_log(self):
        self.db.add_log("MANUEL_KAYIT", self.stm.stm_speed, "MANUAL", self.stm.stm_mode, self.drone_x, self.drone_y)
        self._refresh_db_table()

    def _reset_drone(self):
        self.drone_x = 190.0
        self.drone_y = 150.0

    def _refresh_db_table(self):
        logs = self.db.get_recent_logs(12)
        total = self.db.get_total_count()
        self.db_title.configure(text=f"NoSQL (TinyDB) Ucus Kayitlari (Toplam: {total})")
        self.db_textbox.configure(state="normal")
        self.db_textbox.delete("1.0", "end")
        for doc in logs:
            line = (
                f"[{doc['timestamp']}] {doc['event']:<15} | "
                f"Mod: {doc['stm_mode']:<6} | Hiz: {doc['speed']:>3}% | "
                f"Yon: {doc['direction']:<6} | Konum: ({doc['pos_x']}, {doc['pos_y']})\n"
            )
            self.db_textbox.insert("end", line)
        self.db_textbox.configure(state="disabled")

    def _on_close(self):
        self.stm.stop()
        self.cam.release()
        self.destroy()


if __name__ == "__main__":
    app = VirtualCockpitApp()
    app.mainloop()