"""Opt-in isolated MediaPipe camera worker. Emits observations only."""
import argparse
import json
import math
from pathlib import Path
from statistics import median
from time import monotonic, perf_counter


def emit(**data):
    print(json.dumps(data, allow_nan=False), flush=True)


class Observer:
    def __init__(self):
        self.reference = []
        self.closed_at = self.turned_at = None
        self.last_observed = None

    def observation(self, t, yaw=None, pitch=None, blink_score=None):
        if self.last_observed is not None and t - self.last_observed > 250:
            self.closed_at = self.turned_at = None
        self.last_observed = t
        if yaw is None:
            self.closed_at = self.turned_at = None
            return {"valid": False, "away": False, "blink": False, "yaw": None, "pitch": None}
        if len(self.reference) < 20:
            self.reference.append((yaw, pitch))
            return {"valid": False, "away": False, "blink": False, "yaw": None, "pitch": None}
        yaw -= median(y for y, _ in self.reference)
        pitch -= median(p for _, p in self.reference)
        turned = abs(yaw) > 20 or abs(pitch) > 15
        self.turned_at = (t if self.turned_at is None else self.turned_at) if turned else None
        away = self.turned_at is not None and t - self.turned_at >= 1500
        blink = False
        if blink_score >= 0.55:
            self.closed_at = t if self.closed_at is None else self.closed_at
        elif self.closed_at is not None:
            blink = 55 <= t - self.closed_at <= 550
            self.closed_at = None
        return {"valid": True, "away": away, "blink": blink, "yaw": yaw, "pitch": pitch}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--probe", action="store_true")
    args = parser.parse_args()
    import cv2
    import mediapipe as mp

    options = mp.tasks.vision.FaceLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(args.model)),
        running_mode=mp.tasks.vision.RunningMode.VIDEO, num_faces=1,
        output_face_blendshapes=True, output_facial_transformation_matrixes=True,
    )
    with mp.tasks.vision.FaceLandmarker.create_from_options(options) as recognizer:
        if args.probe:
            emit(status="model_ready")
            return
        capture = cv2.VideoCapture(0)
        if not capture.isOpened():
            capture.release()
            emit(status="camera_unavailable")
            return
        emit(status="calibrating")
        observer, last_t = Observer(), -1
        try:
            while capture.isOpened():
                ok, frame = capture.read()
                t = perf_counter() * 1000
                if not ok:
                    emit(status="camera_unavailable")
                    break
                if t - last_t < 55:
                    continue
                last_t = int(t)
                image = mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
                result = recognizer.detect_for_video(image, last_t)
                if result.facial_transformation_matrixes and result.face_blendshapes:
                    matrix = result.facial_transformation_matrixes[0]
                    yaw = math.degrees(math.atan2(-matrix[2, 0], math.hypot(matrix[0, 0], matrix[1, 0])))
                    pitch = math.degrees(math.atan2(matrix[2, 1], matrix[2, 2]))
                    blend = {item.category_name: item.score for item in result.face_blendshapes[0]}
                    state = observer.observation(t, yaw, pitch, (blend.get("eyeBlinkLeft", 0) +
                                                                 blend.get("eyeBlinkRight", 0)) / 2)
                else:
                    state = observer.observation(t)
                emit(clock_ms=t, **state)
        finally:
            capture.release()


if __name__ == "__main__":
    main()
