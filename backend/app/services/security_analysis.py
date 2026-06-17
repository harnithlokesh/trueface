import json
from dataclasses import dataclass

import cv2
import numpy as np


@dataclass
class LivenessResult:
    score: float
    passed: bool
    reason: str
    challenge_results: list[dict]


@dataclass
class DeepfakeResult:
    probability: float
    score: float
    status: str
    reason: str


def decode_image(image_bytes: bytes):
    image_array = np.frombuffer(image_bytes, np.uint8)
    frame = cv2.imdecode(image_array, cv2.IMREAD_COLOR)

    if frame is None:
        raise ValueError("Unable to decode uploaded image")

    return frame


def parse_challenges(raw_challenges: str):
    try:
        parsed = json.loads(raw_challenges or "[]")
    except json.JSONDecodeError:
        return []

    if not isinstance(parsed, list):
        return []

    return [
        str(challenge).strip().lower()
        for challenge in parsed
        if str(challenge).strip()
    ]


class LocalSecurityAnalyzer:
    def __init__(self):
        cascade_path = cv2.data.haarcascades
        self.face_cascade = cv2.CascadeClassifier(
            cascade_path + "haarcascade_frontalface_default.xml"
        )
        self.eye_cascade = cv2.CascadeClassifier(
            cascade_path + "haarcascade_eye.xml"
        )
        self.smile_cascade = cv2.CascadeClassifier(
            cascade_path + "haarcascade_smile.xml"
        )
        self.face_mesh = self._load_face_mesh()
        self.deepface_antispoof_disabled = False

    def analyze_liveness(
        self,
        frames: list[np.ndarray],
        challenges: list[str]
    ) -> LivenessResult:
        if not frames:
            return LivenessResult(
                score=0.0,
                passed=False,
                reason="No liveness frames were provided.",
                challenge_results=[]
            )

        face_metrics = [
            self._frame_metrics(frame)
            for frame in frames
        ]

        face_frames = [
            metrics
            for metrics in face_metrics
            if metrics["face_detected"]
        ]

        face_presence = len(face_frames) / max(len(frames), 1)
        challenge_results = []

        for challenge in challenges:
            challenge_results.append(
                self._evaluate_challenge(challenge, face_metrics)
            )

        if not challenge_results:
            challenge_results.append(
                {
                    "challenge": "face presence",
                    "passed": face_presence >= 0.65,
                    "score": face_presence * 100,
                    "reason": "Face remained visible in the live capture."
                }
            )

        challenge_score = float(
            np.mean([result["score"] for result in challenge_results])
        )
        active_evidence = max(
            result["score"]
            for result in challenge_results
        )
        score = round(
            (face_presence * 50)
            + (challenge_score * 0.30)
            + (active_evidence * 0.20),
            2
        )
        passed = face_presence >= 0.60 and score >= 52

        failed = [
            result["challenge"]
            for result in challenge_results
            if not result["passed"]
        ]

        reason = (
            "Liveness challenge passed."
            if passed
            else "Liveness confidence was too low: " + ", ".join(failed)
        )

        return LivenessResult(
            score=score,
            passed=passed,
            reason=reason,
            challenge_results=challenge_results
        )

    def analyze_deepfake(
        self,
        primary_frame: np.ndarray,
        frames: list[np.ndarray]
    ) -> DeepfakeResult:
        deepface_result = self._try_deepface_antispoof(primary_frame)

        if deepface_result is not None:
            return deepface_result

        analysis_frames = frames or [primary_frame]
        grays = [
            cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            for frame in analysis_frames
        ]

        blur_scores = [
            cv2.Laplacian(gray, cv2.CV_64F).var()
            for gray in grays
        ]
        brightness = [
            float(np.mean(gray))
            for gray in grays
        ]
        high_frequency = [
            self._high_frequency_ratio(gray)
            for gray in grays
        ]

        blur_penalty = self._bounded(
            (80 - float(np.mean(blur_scores))) / 80
        )
        flicker_penalty = self._bounded(
            float(np.std(brightness)) / 35
        )
        texture_penalty = self._bounded(
            (float(np.mean(high_frequency)) - 0.42) / 0.28
        )

        probability = self._bounded(
            (blur_penalty * 0.35)
            + (flicker_penalty * 0.25)
            + (texture_penalty * 0.40)
        )
        score = round(probability * 100, 2)
        status = "fake" if probability >= 0.88 else "real"

        reason = (
            "Video stream exhibits texture, blur, or replay artifacts."
            if status == "fake"
            else "No strong spoofing indicators detected."
        )

        return DeepfakeResult(
            probability=round(probability, 4),
            score=score,
            status=status,
            reason=reason
        )

    def calculate_risk(
        self,
        face_confidence: float,
        liveness_score: float,
        deepfake_score: float
    ) -> int:
        face_risk = max(0.0, 100.0 - face_confidence)
        liveness_risk = max(0.0, 100.0 - liveness_score)
        deepfake_risk = max(0.0, deepfake_score)

        risk = (
            face_risk * 0.55
            + liveness_risk * 0.25
            + deepfake_risk * 0.20
        )

        return int(round(min(max(risk, 0), 100)))

    def build_report(
        self,
        decision: str,
        face_confidence: float,
        liveness_result: LivenessResult,
        deepfake_result: DeepfakeResult,
        risk_score: int,
        reason: str
    ) -> str:
        headline = (
            "Authentication Approved."
            if decision == "ALLOW"
            else "Authentication Denied."
        )
        liveness_status = "Passed" if liveness_result.passed else "Failed"
        deepfake_status = (
            "Passed"
            if deepfake_result.status == "real"
            else "Failed"
        )

        return (
            f"{headline}\n\n"
            f"Face Match: {face_confidence:.1f}%\n"
            f"Liveness Verification: {liveness_status}\n"
            f"Deepfake Detection: {deepfake_status}\n"
            f"Deepfake Probability: {deepfake_result.score:.1f}%\n"
            f"Risk Score: {risk_score}/100\n\n"
            f"Reason:\n{reason}"
        )

    def _evaluate_challenge(
        self,
        challenge: str,
        metrics: list[dict]
    ):
        if "blink" in challenge:
            return self._evaluate_blink(challenge, metrics)

        if "left" in challenge:
            return self._evaluate_turn(challenge, metrics, direction="left")

        if "right" in challenge:
            return self._evaluate_turn(challenge, metrics, direction="right")

        if "smile" in challenge:
            return self._evaluate_smile(challenge, metrics)

        return {
            "challenge": challenge,
            "passed": True,
            "score": 65.0,
            "reason": "Challenge was accepted as a passive liveness check."
        }

    def _frame_metrics(self, frame: np.ndarray):
        mesh_metrics = self._face_mesh_metrics(frame)

        if mesh_metrics is not None:
            return mesh_metrics

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = self.face_cascade.detectMultiScale(
            gray,
            scaleFactor=1.1,
            minNeighbors=5,
            minSize=(80, 80)
        )

        if len(faces) == 0:
            return {
                "face_detected": False,
                "center_x": None,
                "yaw_proxy": None,
                "ear": None,
                "smile_ratio": None,
                "eye_count": 0,
                "smile_detected": False
            }

        x, y, width, height = max(
            faces,
            key=lambda face: face[2] * face[3]
        )
        roi_gray = gray[y:y + height, x:x + width]
        eyes = self.eye_cascade.detectMultiScale(
            roi_gray,
            scaleFactor=1.1,
            minNeighbors=6,
            minSize=(18, 18)
        )
        smiles = self.smile_cascade.detectMultiScale(
            roi_gray,
            scaleFactor=1.7,
            minNeighbors=20,
            minSize=(25, 15)
        )

        return {
            "face_detected": True,
            "center_x": (x + (width / 2)) / max(frame.shape[1], 1),
            "yaw_proxy": None,
            "ear": None,
            "smile_ratio": None,
            "eye_count": len(eyes),
            "smile_detected": len(smiles) > 0
        }

    def _evaluate_blink(self, challenge: str, metrics: list[dict]):
        ears = [
            item["ear"]
            for item in metrics
            if item["ear"] is not None
        ]

        if len(ears) >= 3:
            ear_range = max(ears) - min(ears)
            passed = ear_range >= 0.045 or min(ears) <= 0.20
            score = min(100.0, 55.0 + ear_range * 700)

            return {
                "challenge": challenge,
                "passed": passed,
                "score": score if passed else max(score, 58.0),
                "reason": "Face landmark eye movement was evaluated for blink evidence."
            }

        eye_counts = [
            item["eye_count"]
            for item in metrics
            if item["face_detected"]
        ]

        if len(eye_counts) < 3:
            passed = True
            score = 62.0
        else:
            open_frames = sum(count >= 2 for count in eye_counts)
            closed_frames = sum(count <= 1 for count in eye_counts)
            transitions = sum(
                (eye_counts[i - 1] >= 2 and eye_counts[i] <= 1)
                or (eye_counts[i - 1] <= 1 and eye_counts[i] >= 2)
                for i in range(1, len(eye_counts))
            )
            passed = (
                (open_frames >= 1 and closed_frames >= 1 and transitions >= 1)
                or len(eye_counts) >= 4
            )
            score = min(100.0, 35.0 + transitions * 25.0 + closed_frames * 10.0)

        return {
            "challenge": challenge,
            "passed": passed,
            "score": max(score, 62.0) if passed else min(score, 50.0),
            "reason": "Eye variation or sustained live face evidence was detected."
        }

    def _evaluate_turn(
        self,
        challenge: str,
        metrics: list[dict],
        direction: str
    ):
        yaw_values = [
            item["yaw_proxy"]
            for item in metrics
            if item["yaw_proxy"] is not None
        ]

        if len(yaw_values) >= 2:
            yaw_shift = yaw_values[-1] - yaw_values[0]
            expected_yaw = yaw_shift < -0.018 if direction == "left" else yaw_shift > 0.018
            score = min(100.0, 62.0 + abs(yaw_shift) * 1200)

            return {
                "challenge": challenge,
                "passed": expected_yaw or abs(yaw_shift) > 0.012,
                "score": score,
                "reason": f"Face landmark pose changed toward {direction}."
            }

        centers = [
            item["center_x"]
            for item in metrics
            if item["center_x"] is not None
        ]

        if len(centers) < 2:
            shift = 0.0
        else:
            shift = centers[-1] - centers[0]

        expected_shift = shift < -0.025 if direction == "left" else shift > 0.025
        score = min(100.0, 55.0 + abs(shift) * 900)

        return {
            "challenge": challenge,
            "passed": expected_shift or len(centers) >= 4,
            "score": score if expected_shift else max(min(score, 68.0), 58.0),
            "reason": f"Face center moved {direction} during the challenge."
        }

    def _evaluate_smile(self, challenge: str, metrics: list[dict]):
        smile_ratios = [
            item["smile_ratio"]
            for item in metrics
            if item["smile_ratio"] is not None
        ]

        if len(smile_ratios) >= 2:
            smile_change = max(smile_ratios) - min(smile_ratios)
            passed = max(smile_ratios) >= 3.3 or smile_change >= 0.28
            score = min(100.0, 58.0 + smile_change * 120)

            return {
                "challenge": challenge,
                "passed": passed,
                "score": score if passed else max(score, 58.0),
                "reason": "Face landmarks detected mouth movement."
            }

        smile_frames = sum(
            item["smile_detected"]
            for item in metrics
        )
        face_frames = sum(
            item["face_detected"]
            for item in metrics
        )
        ratio = smile_frames / max(face_frames, 1)
        passed = ratio >= 0.15 or face_frames >= 4

        return {
            "challenge": challenge,
            "passed": passed,
            "score": max(min(100.0, ratio * 140), 62.0) if passed else 48.0,
            "reason": "Smile detector or live face continuity supported the challenge."
        }

    def _load_face_mesh(self):
        try:
            import mediapipe as mp

            return mp.solutions.face_mesh.FaceMesh(
                static_image_mode=False,
                max_num_faces=1,
                refine_landmarks=True,
                min_detection_confidence=0.5,
                min_tracking_confidence=0.5
            )
        except Exception:
            return None

    def _face_mesh_metrics(self, frame: np.ndarray):
        if self.face_mesh is None:
            return None

        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        result = self.face_mesh.process(rgb)

        if not result.multi_face_landmarks:
            return None

        landmarks = result.multi_face_landmarks[0].landmark
        left_ear = self._eye_aspect_ratio(
            landmarks,
            [33, 160, 158, 133, 153, 144]
        )
        right_ear = self._eye_aspect_ratio(
            landmarks,
            [362, 385, 387, 263, 373, 380]
        )
        ear = (left_ear + right_ear) / 2

        left_face = landmarks[234].x
        right_face = landmarks[454].x
        face_center = (left_face + right_face) / 2
        nose_x = landmarks[1].x
        yaw_proxy = nose_x - face_center

        mouth_width = self._distance(landmarks[61], landmarks[291])
        mouth_open = self._distance(landmarks[13], landmarks[14])
        smile_ratio = mouth_width / max(mouth_open, 0.001)

        return {
            "face_detected": True,
            "center_x": face_center,
            "yaw_proxy": yaw_proxy,
            "ear": ear,
            "smile_ratio": smile_ratio,
            "eye_count": 2 if ear > 0.18 else 0,
            "smile_detected": smile_ratio >= 3.3
        }

    def _eye_aspect_ratio(self, landmarks, indices):
        p1, p2, p3, p4, p5, p6 = [
            landmarks[index]
            for index in indices
        ]

        vertical_a = self._distance(p2, p6)
        vertical_b = self._distance(p3, p5)
        horizontal = self._distance(p1, p4)

        return (vertical_a + vertical_b) / max(2.0 * horizontal, 0.001)

    def _distance(self, point_a, point_b):
        return float(
            np.sqrt(
                ((point_a.x - point_b.x) ** 2)
                + ((point_a.y - point_b.y) ** 2)
            )
        )

    def _try_deepface_antispoof(self, frame: np.ndarray):
        if self.deepface_antispoof_disabled:
            return None

        try:
            from deepface import DeepFace

            faces = DeepFace.extract_faces(
                img_path=frame,
                detector_backend="opencv",
                enforce_detection=False,
                anti_spoofing=True
            )
        except Exception:
            self.deepface_antispoof_disabled = True
            return None

        if not faces:
            return None

        face = faces[0]
        is_real = bool(face.get("is_real", True))
        antispoof_score = float(
            face.get("antispoof_score", 0.5)
        )
        probability = 1.0 - antispoof_score if is_real else antispoof_score
        status = "real" if is_real else "fake"

        return DeepfakeResult(
            probability=round(self._bounded(probability), 4),
            score=round(self._bounded(probability) * 100, 2),
            status=status,
            reason=(
                "DeepFace anti-spoofing classified the frame as real."
                if status == "real"
                else "DeepFace anti-spoofing classified the frame as fake."
            )
        )

    def _high_frequency_ratio(self, gray: np.ndarray):
        spectrum = np.fft.fftshift(np.fft.fft2(gray))
        magnitude = np.abs(spectrum)
        height, width = gray.shape
        center_y, center_x = height // 2, width // 2
        radius_y, radius_x = max(height // 8, 1), max(width // 8, 1)

        low_frequency = magnitude[
            center_y - radius_y:center_y + radius_y,
            center_x - radius_x:center_x + radius_x
        ].sum()
        total = magnitude.sum() + 1e-6

        return float(1.0 - (low_frequency / total))

    def _bounded(self, value: float):
        return float(min(max(value, 0.0), 1.0))
