import Webcam from "react-webcam";
import { useRef, useState } from "react";
import api from "../services/api";
import FaceGuide from "../components/FaceGuide";

function Enroll() {
    const webcamRef = useRef(null);
    const [message, setMessage] = useState("");
    const [instruction, setInstruction] = useState("Press Start Enrollment");
    const [step, setStep] = useState(0);
    const [loading, setLoading] = useState(false);

    const captureFrame = async () => {
        const imageSrc = webcamRef.current?.getScreenshot();

        if (!imageSrc) {
            throw new Error("Camera capture failed");
        }

        const blob = await (await fetch(imageSrc)).blob();

        return new File([blob], "face.jpg", {
            type: "image/jpeg"
        });
    };

    const wait = (ms) =>
        new Promise((resolve) =>
            setTimeout(resolve, ms)
        );

    const startEnrollment = async () => {
        try {
            setLoading(true);
            setMessage("");

            const instructions = [
                "Look Straight",
                "Turn Left",
                "Turn Right",
                "Look Up",
                "Look Down"
            ];

            const formData = new FormData();

            for (let i = 0; i < instructions.length; i++) {
                setInstruction(instructions[i]);
                setStep(i + 1);

                await wait(2000);

                const image = await captureFrame();
                formData.append("images", image);
            }

            setInstruction("Processing Face...");

            const response = await api.post("/face/enroll", formData);

            setMessage(response.data.message);
            setInstruction("Enrollment Complete");
        } catch (error) {
            console.log(error);

            setMessage(
                error.response?.data?.detail ||
                error.message ||
                "Enrollment failed"
            );
        } finally {
            setLoading(false);
        }
    };

    return (
        <div>
            <h1>Face Enrollment</h1>
            <div className="auth-stage">
                <FaceGuide
                    prompt={instruction}
                    active={loading}
                />

                <h2 className="prompt-text">{instruction}</h2>
            </div>

            {step > 0 && <h3>Step {step} / 5</h3>}

            <Webcam
                ref={webcamRef}
                screenshotFormat="image/jpeg"
                className="webcam-preview"
            />

            <br />

            <button
                disabled={loading}
                onClick={startEnrollment}
            >
                {loading ? "Enrolling..." : "Start Enrollment"}
            </button>

            <p>{message}</p>
        </div>
    );
}

export default Enroll;
