import Webcam from "react-webcam";
import { useRef, useState } from "react";
import api from "../services/api";
import FaceGuide from "../components/FaceGuide";

const CHALLENGES = [
    "Blink Twice",
    "Turn Left",
    "Turn Right",
    "Smile"
];
const FRAMES_PER_CHALLENGE = 6;
const FRAME_INTERVAL_MS = 320;

const wait = (ms) =>
    new Promise((resolve) =>
        setTimeout(resolve, ms)
    );

function pickChallenges() {
    return [...CHALLENGES]
        .sort(() => Math.random() - 0.5)
        .slice(0, 3);
}

function Verify() {
    const webcamRef = useRef(null);
    const [result, setResult] = useState("");
    const [similarity, setSimilarity] = useState(null);
    const [securityReport, setSecurityReport] = useState("");
    const [metrics, setMetrics] = useState(null);
    const [currentChallenge, setCurrentChallenge] = useState("Look Straight");
    const [challengeSet, setChallengeSet] = useState(() => pickChallenges());
    const [loading, setLoading] = useState(false);

    const captureBlob = async () => {
        const imageSrc = webcamRef.current?.getScreenshot();

        if (!imageSrc) {
            throw new Error("Failed to capture image");
        }

        return (await fetch(imageSrc)).blob();
    };

    const verifyFace = async () => {
        try {
            setLoading(true);
            setSimilarity(null);
            setSecurityReport("");
            setMetrics(null);
            setResult("Scanning Face...");

            const formData = new FormData();
            const activeChallenges = [
                "Look Straight",
                ...pickChallenges()
            ];

            setChallengeSet(activeChallenges);

            for (const challenge of activeChallenges) {
                setCurrentChallenge(challenge);
                setResult(challenge);

                for (
                    let frameIndex = 0;
                    frameIndex < FRAMES_PER_CHALLENGE;
                    frameIndex++
                ) {
                    await wait(FRAME_INTERVAL_MS);

                    const challengeBlob = await captureBlob();

                    formData.append(
                        "challenge_frames",
                        challengeBlob,
                        `${challenge}-${frameIndex}.jpg`
                    );
                }
            }

            setCurrentChallenge("Look Straight");
            setResult("Running security analysis...");

            const blob = await captureBlob();

            formData.append("image", blob, "verify.jpg");
            formData.append("challenges", JSON.stringify(activeChallenges));

            const response = await api.post("/face/verify-live", formData);

            setResult(
                response.data.decision === "ALLOW"
                    ? "Identity Verified"
                    : "Authentication Denied"
            );

            setSimilarity(response.data.similarity);
            setSecurityReport(response.data.security_report);
            setMetrics(response.data);
        } catch (error) {
            console.log(error);

            setResult(
                error.response?.data?.detail ||
                "Verification failed"
            );
        } finally {
            setLoading(false);
        }
    };

    return (
        <div>
            <h1>Face Verification</h1>

            <div className="auth-stage">
                <FaceGuide
                    prompt={currentChallenge}
                    active={loading}
                />

                <h2 className="prompt-text">
                    {loading ? currentChallenge : "Ready for challenge"}
                </h2>
            </div>

            <div className="challenge-list">
                {challengeSet.map((challenge) => (
                    <span
                        key={challenge}
                        className={
                            challenge === currentChallenge
                                ? "challenge-pill challenge-pill--active"
                                : "challenge-pill"
                        }
                    >
                        {challenge}
                    </span>
                ))}
            </div>

            <Webcam
                ref={webcamRef}
                screenshotFormat="image/jpeg"
                className="webcam-preview"
            />

            <br />

            <button
                disabled={loading}
                onClick={verifyFace}
            >
                {loading ? "Verifying..." : "Verify Face"}
            </button>

            <h2>{result}</h2>

            {similarity !== null && (
                <p>Similarity: {similarity}</p>
            )}

            {metrics && (
                <div className="metric-grid">
                    <div>
                        <strong>{metrics.face_confidence}%</strong>
                        <span>Face Confidence</span>
                    </div>
                    <div>
                        <strong>{metrics.liveness_score}%</strong>
                        <span>Liveness</span>
                    </div>
                    <div>
                        <strong>{metrics.deepfake_score}%</strong>
                        <span>Deepfake Score</span>
                    </div>
                    <div>
                        <strong>{metrics.risk_score}/100</strong>
                        <span>Risk</span>
                    </div>
                </div>
            )}

            {securityReport && (
                <pre className="security-report">
                    {securityReport}
                </pre>
            )}
        </div>
    );
}

export default Verify;
