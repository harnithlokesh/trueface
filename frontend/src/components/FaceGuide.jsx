const directionMap = {
    "Turn Left": "left",
    "Turn Right": "right",
    "Look Up": "up",
    "Look Down": "down",
    "Blink Twice": "blink",
    Smile: "smile"
};

function FaceGuide({ prompt = "Look Straight", active = false }) {
    const direction = directionMap[prompt] || "center";

    return (
        <div
            className={`face-guide face-guide--${direction} ${
                active ? "face-guide--active" : ""
            }`}
            aria-hidden="true"
        >
            <div className="face-guide__head">
                <div className="face-guide__scan" />
                <div className="face-guide__eye face-guide__eye--left" />
                <div className="face-guide__eye face-guide__eye--right" />
                <div className="face-guide__nose" />
                <div className="face-guide__mouth" />
            </div>
        </div>
    );
}

export default FaceGuide;
