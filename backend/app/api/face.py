from fastapi import APIRouter
from fastapi import UploadFile
from fastapi import File
from fastapi import Form
from fastapi import Depends
from fastapi import HTTPException

from sqlalchemy.orm import Session
from sqlalchemy import Integer
from sqlalchemy import func

from sklearn.metrics.pairwise import cosine_similarity

import numpy as np

import tempfile
import os

from app.database.database import get_db
from app.core.dependencies import get_current_user

from app.models.user import User
from app.models.face_embedding import FaceEmbedding
from app.models.verification_log import VerificationLog
from app.models.authentication_attempt import AuthenticationAttempt
from app.services.security_analysis import (
    LocalSecurityAnalyzer,
    decode_image,
    parse_challenges
)

router = APIRouter(
    prefix="/face",
    tags=["Face Verification"]
)


def get_deepface():
    from deepface import DeepFace

    return DeepFace


security_analyzer = LocalSecurityAnalyzer()


def log_authentication_attempt(
    db: Session,
    user_id: int,
    face_confidence: float,
    liveness_score: float,
    deepfake_score: float,
    risk_score: int,
    decision: str,
    reason: str
):
    attempt = AuthenticationAttempt(
        user_id=user_id,
        face_confidence=round(face_confidence, 2),
        liveness_score=round(liveness_score, 2),
        deepfake_score=round(deepfake_score, 2),
        risk_score=risk_score,
        decision=decision,
        reason=reason
    )

    db.add(attempt)
    db.commit()

    return attempt


def get_average_embedding(frames: list[np.ndarray]):
    embeddings = []
    deepface = get_deepface()

    selected_frames = (
        [frames[0]]
        + frames[1::max(len(frames) // 2, 1)][:2]
    )

    for frame in selected_frames:
        try:
            result = deepface.represent(
                img_path=frame,
                model_name="Facenet512",
                detector_backend="opencv",
                enforce_detection=False
            )
            embeddings.append(
                result[0]["embedding"]
            )
        except Exception:
            continue

    if not embeddings:
        raise HTTPException(
            status_code=400,
            detail="Unable to extract a face embedding from the live capture"
        )

    return np.mean(
        embeddings,
        axis=0
    ).tolist()


@router.post("/enroll")
async def enroll_face(
    images: list[UploadFile] = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    temp_files = []

    try:

        embeddings = []

        for image in images:

            temp_file = tempfile.NamedTemporaryFile(
                delete=False,
                suffix=".jpg"
            )

            temp_file.write(
                await image.read()
            )

            temp_file.close()

            temp_files.append(
                temp_file.name
            )

            result = get_deepface().represent(
                img_path=temp_file.name,
                model_name="Facenet512",
                enforce_detection=False
            )

            embeddings.append(
                result[0]["embedding"]
            )

        if len(embeddings) == 0:

            raise HTTPException(
                status_code=400,
                detail="No valid face samples found"
            )

        average_embedding = (
            np.mean(
                embeddings,
                axis=0
            ).tolist()
        )

        existing = (
            db.query(FaceEmbedding)
            .filter(
                FaceEmbedding.user_id ==
                current_user.id
            )
            .first()
        )

        if existing:

            existing.embedding = (
                average_embedding
            )

        else:

            db.add(
                FaceEmbedding(
                    user_id=current_user.id,
                    embedding=average_embedding
                )
            )

        current_user.face_enrolled = True

        db.commit()

        return {
            "message":
                "Face enrolled successfully",
            "user_id":
                current_user.id,
            "samples_used":
                len(embeddings)
        }

    except HTTPException:
        raise

    except Exception as e:

        raise HTTPException(
            status_code=500,
            detail=str(e)
        )

    finally:

        for file_path in temp_files:

            if os.path.exists(
                file_path
            ):
                os.unlink(
                    file_path
                )


@router.post("/verify-live")
async def verify_live(
    image: UploadFile = File(...),
    challenge_frames: list[UploadFile] | None = File(default=None),
    challenges: str = Form(default="[]"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    stored_face = (
        db.query(FaceEmbedding)
        .filter(
            FaceEmbedding.user_id ==
            current_user.id
        )
        .first()
    )

    if not stored_face:

        raise HTTPException(
            status_code=404,
            detail="No enrolled face found"
        )

    try:

        image_bytes = await image.read()
        primary_frame = decode_image(image_bytes)
        captured_frames = []

        for challenge_frame in challenge_frames or []:
            frame_bytes = await challenge_frame.read()
            captured_frames.append(
                decode_image(frame_bytes)
            )

        if not captured_frames:
            captured_frames = [primary_frame]

        challenge_names = parse_challenges(challenges)

        liveness_result = security_analyzer.analyze_liveness(
            captured_frames,
            challenge_names
        )

        if not liveness_result.passed:
            risk_score = 100
            reason = liveness_result.reason
            report = security_analyzer.build_report(
                "DENY",
                0.0,
                liveness_result,
                security_analyzer.analyze_deepfake(
                    primary_frame,
                    captured_frames
                ),
                risk_score,
                reason
            )

            log_authentication_attempt(
                db=db,
                user_id=current_user.id,
                face_confidence=0.0,
                liveness_score=liveness_result.score,
                deepfake_score=0.0,
                risk_score=risk_score,
                decision="DENY",
                reason=reason
            )

            return {
                "verified": False,
                "decision": "DENY",
                "reason": reason,
                "face_confidence": 0.0,
                "liveness_score": liveness_result.score,
                "deepfake_score": 0.0,
                "deepfake_probability": 0.0,
                "deepfake_status": "not_evaluated",
                "risk_score": risk_score,
                "security_report": report,
                "challenge_results": liveness_result.challenge_results,
                "user_id": current_user.id
            }

        deepfake_result = security_analyzer.analyze_deepfake(
            primary_frame,
            captured_frames
        )

        if deepfake_result.status == "fake":
            risk_score = 100
            reason = deepfake_result.reason
            report = security_analyzer.build_report(
                "DENY",
                0.0,
                liveness_result,
                deepfake_result,
                risk_score,
                reason
            )

            log_authentication_attempt(
                db=db,
                user_id=current_user.id,
                face_confidence=0.0,
                liveness_score=liveness_result.score,
                deepfake_score=deepfake_result.score,
                risk_score=risk_score,
                decision="DENY",
                reason=reason
            )

            return {
                "verified": False,
                "decision": "DENY",
                "reason": reason,
                "face_confidence": 0.0,
                "liveness_score": liveness_result.score,
                "deepfake_score": deepfake_result.score,
                "deepfake_probability": deepfake_result.probability,
                "deepfake_status": deepfake_result.status,
                "risk_score": risk_score,
                "security_report": report,
                "challenge_results": liveness_result.challenge_results,
                "user_id": current_user.id
            }

        recognition_frames = [
            primary_frame,
            captured_frames[len(captured_frames) // 2],
            captured_frames[-1]
        ]

        new_embedding = get_average_embedding(
            recognition_frames
        )

        similarity = float(
            cosine_similarity(
                [stored_face.embedding],
                [new_embedding]
            )[0][0]
        )

        THRESHOLD = 0.50

        face_confidence = round(
            max(0.0, min(similarity * 100, 100.0)),
            2
        )

        verified = bool(
            similarity >= THRESHOLD
        )

        risk_score = security_analyzer.calculate_risk(
            face_confidence,
            liveness_result.score,
            deepfake_result.score
        )

        decision = (
            "ALLOW"
            if verified and risk_score <= 65
            else "DENY"
        )

        reason = (
            "No spoofing indicators detected. Face recognized successfully."
            if decision == "ALLOW"
            else "Face match confidence or risk score did not meet policy."
        )

        report = security_analyzer.build_report(
            decision,
            face_confidence,
            liveness_result,
            deepfake_result,
            risk_score,
            reason
        )

        log = VerificationLog(
            user_id=current_user.id,
            similarity=similarity,
            verified=decision == "ALLOW"
        )

        db.add(log)

        db.commit()

        log_authentication_attempt(
            db=db,
            user_id=current_user.id,
            face_confidence=face_confidence,
            liveness_score=liveness_result.score,
            deepfake_score=deepfake_result.score,
            risk_score=risk_score,
            decision=decision,
            reason=reason
        )

        return {
            "verified":
                decision == "ALLOW",
            "decision":
                decision,
            "similarity":
                round(
                    similarity,
                    4
                ),
            "face_confidence":
                face_confidence,
            "liveness_score":
                liveness_result.score,
            "deepfake_score":
                deepfake_result.score,
            "deepfake_probability":
                deepfake_result.probability,
            "deepfake_status":
                deepfake_result.status,
            "risk_score":
                risk_score,
            "security_report":
                report,
            "reason":
                reason,
            "challenge_results":
                liveness_result.challenge_results,
            "threshold":
                THRESHOLD,
            "user_id":
                current_user.id
        }

    except HTTPException:
        raise

    except Exception as e:

        raise HTTPException(
            status_code=500,
            detail=str(e)
        )

    finally:
        pass


@router.get("/status")
def face_status(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    face = (
        db.query(FaceEmbedding)
        .filter(
            FaceEmbedding.user_id ==
            current_user.id
        )
        .first()
    )

    return {
        "enrolled":
            face is not None,
        "user_id":
            current_user.id
    }


@router.get("/history")
def verification_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    logs = (
        db.query(VerificationLog)
        .filter(
            VerificationLog.user_id ==
            current_user.id
        )
        .order_by(
            VerificationLog.created_at.desc()
        )
        .all()
    )

    return [
        {
            "id": log.id,
            "similarity":
                round(
                    log.similarity,
                    4
                ),
            "verified":
                log.verified,
            "created_at":
                log.created_at
        }
        for log in logs
    ]


@router.get("/security-summary")
def security_summary(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    attempts = (
        db.query(AuthenticationAttempt)
        .filter(
            AuthenticationAttempt.user_id ==
            current_user.id
        )
        .order_by(
            AuthenticationAttempt.timestamp.asc()
        )
        .all()
    )

    total = len(attempts)
    failed = sum(
        attempt.decision != "ALLOW"
        for attempt in attempts
    )
    deepfake_blocked = sum(
        attempt.decision != "ALLOW"
        and attempt.deepfake_score >= 72
        for attempt in attempts
    )
    average_risk = (
        round(
            sum(
                attempt.risk_score
                for attempt in attempts
            ) / total,
            2
        )
        if total
        else 0
    )

    recent_attempts = attempts[-12:]

    grouped = (
        db.query(
            func.date(AuthenticationAttempt.timestamp).label("day"),
            func.count(AuthenticationAttempt.id).label("total"),
            func.sum(
                func.cast(
                    AuthenticationAttempt.decision != "ALLOW",
                    Integer
                )
            ).label("failed")
        )
        .filter(
            AuthenticationAttempt.user_id ==
            current_user.id
        )
        .group_by("day")
        .order_by("day")
        .all()
    )

    return {
        "total_logins": total,
        "failed_attempts": failed,
        "deepfake_attempts_blocked": deepfake_blocked,
        "average_risk_score": average_risk,
        "risk_trend": [
            {
                "timestamp": attempt.timestamp,
                "risk_score": attempt.risk_score,
                "decision": attempt.decision,
                "deepfake_score": attempt.deepfake_score
            }
            for attempt in recent_attempts
        ],
        "login_history": [
            {
                "date": str(row.day),
                "total": int(row.total or 0),
                "failed": int(row.failed or 0)
            }
            for row in grouped
        ],
        "deepfake_stats": [
            {
                "timestamp": attempt.timestamp,
                "deepfake_score": attempt.deepfake_score,
                "blocked": (
                    attempt.decision != "ALLOW"
                    and attempt.deepfake_score >= 72
                )
            }
            for attempt in recent_attempts
        ]
    }
