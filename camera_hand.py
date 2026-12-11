import math
import os
import urllib.request
import cv2
import mediapipe as mp
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision as mp_vision

MODEL_URL = "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task"
MODEL_PATH = "hand_landmarker.task"

HAND_CONNECTIONS = [
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12),
    (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (17, 18), (18, 19), (19, 20),
    (0, 17),
]


class HandTracker:
    def __init__(self, cam_index=0):
        if not os.path.exists(MODEL_PATH):
            urllib.request.urlretrieve(MODEL_URL, MODEL_PATH)

        base_options = mp_python.BaseOptions(model_asset_path=MODEL_PATH)
        options = mp_vision.HandLandmarkerOptions(
            base_options=base_options,
            num_hands=1,
            min_hand_detection_confidence=0.3,
            min_hand_presence_confidence=0.3,
            min_tracking_confidence=0.3,
        )
        self.landmarker = mp_vision.HandLandmarker.create_from_options(options)
        self.cap = cv2.VideoCapture(cam_index)

    def read_frame(self):
        if not self.cap.isOpened():
            return None, 0, "NO_CAM", False

        ret, frame = self.cap.read()
        if not ret:
            return None, 0, "NO_FRAME", False

        frame = cv2.flip(frame, 1)
        h, w, _ = frame.shape
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        mp_img = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)

        result = self.landmarker.detect(mp_img)
        speed = 0
        direction = "HOVER"
        hand_found = False

        if result.hand_landmarks:
            hand_found = True
            lm = result.hand_landmarks[0]

            # Iskeleti ciz
            for s, e in HAND_CONNECTIONS:
                x1, y1 = int(lm[s].x * w), int(lm[s].y * h)
                x2, y2 = int(lm[e].x * w), int(lm[e].y * h)
                cv2.line(frame, (x1, y1), (x2, y2), (0, 220, 150), 2)

            for p in lm:
                px, py = int(p.x * w), int(p.y * h)
                cv2.circle(frame, (px, py), 4, (255, 255, 255), -1)

            # Avuc boyutu (uzakliktan bagimsiz olcum icin referans)
            dx = lm[9].x - lm[0].x
            dy = lm[9].y - lm[0].y
            palm_size = math.hypot(dx, dy) + 1e-6

            # Basparmak (4) - Isaret parmagi (8) acikligina gore hiz (0-100)
            pinch_dist = math.hypot(lm[4].x - lm[8].x, lm[4].y - lm[8].y)
            ratio = pinch_dist / palm_size
            speed = int(max(0, min(100, (ratio - 0.30) / 0.85 * 100)))

            # Elin baktigi yone gore yon belirleme (Bilek 0 -> Orta parmak koku 9)
            if speed < 10:
                speed = 0
                direction = "HOVER"
            elif abs(dx) > abs(dy):
                direction = "RIGHT" if dx > 0 else "LEFT"
            else:
                direction = "UP" if dy < 0 else "DOWN"

            cv2.putText(
                frame,
                f"HIZ: {speed}% | YON: {direction}",
                (12, 32),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.75,
                (0, 255, 180),
                2,
            )
        else:
            cv2.putText(
                frame,
                "EL ALGILANMADI",
                (12, 32),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.75,
                (0, 120, 255),
                2,
            )

        return frame, speed, direction, hand_found

    def release(self):
        if self.cap.isOpened():
            self.cap.release()