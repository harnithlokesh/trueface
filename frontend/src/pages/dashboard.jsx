import { useEffect, useState } from "react";
import api from "../services/api";

function Dashboard({ setPage }) {
    const [profile, setProfile] = useState(null);
    const [securitySummary, setSecuritySummary] = useState(null);
    const [error, setError] = useState("");

    useEffect(() => {
        const loadProfile = async () => {
            try {
                const [profileResponse, summaryResponse] = await Promise.all([
                    api.get("/users/profile"),
                    api.get("/face/security-summary")
                ]);

                setProfile(profileResponse.data);
                setSecuritySummary(summaryResponse.data);
            } catch (error) {
                setError(
                    error.response?.data?.detail ||
                    "Unable to load profile"
                );
            }
        };

        loadProfile();
    }, []);

    if (error) {
        return <h2>{error}</h2>;
    }

    if (!profile) {
        return <h2>Loading...</h2>;
    }

    return (
        <div>
            <h1>Welcome, {profile.username}</h1>

            <h3>
                {profile.face_enrolled ? "Face Enrolled" : "No Face Enrolled"}
            </h3>

            <p>Total Verifications: {profile.total_verifications}</p>
            <p>Successful: {profile.successful_verifications}</p>
            <p>Failed: {profile.failed_verifications}</p>

            {securitySummary && (
                <>
                    <div className="security-cards">
                        <div>
                            <strong>{securitySummary.total_logins}</strong>
                            <span>Total Logins</span>
                        </div>
                        <div>
                            <strong>{securitySummary.failed_attempts}</strong>
                            <span>Failed Attempts</span>
                        </div>
                        <div>
                            <strong>
                                {securitySummary.deepfake_attempts_blocked}
                            </strong>
                            <span>Deepfake Blocks</span>
                        </div>
                        <div>
                            <strong>
                                {securitySummary.average_risk_score}
                            </strong>
                            <span>Avg Risk Score</span>
                        </div>
                    </div>

                    <div className="chart-grid">
                        <TrendChart
                            title="Risk Score Trend"
                            data={securitySummary.risk_trend.map(
                                (item) => item.risk_score
                            )}
                        />
                        <TrendChart
                            title="Deepfake Score Trend"
                            data={securitySummary.deepfake_stats.map(
                                (item) => item.deepfake_score
                            )}
                        />
                        <BarChart
                            title="Login History"
                            data={securitySummary.login_history}
                        />
                    </div>
                </>
            )}

            <hr />

            <button onClick={() => setPage("verify")}>
                Verify Face
            </button>

            <button onClick={() => setPage("history")}>
                View History
            </button>

            <button onClick={() => setPage("profile")}>
                Profile
            </button>
        </div>
    );
}

function TrendChart({ title, data }) {
    const values = data.length ? data : [0];
    const points = values.map((value, index) => {
        const x = values.length === 1
            ? 150
            : (index / (values.length - 1)) * 300;
        const y = 110 - (Math.min(value, 100) / 100) * 90;

        return `${x},${y}`;
    });

    return (
        <div className="chart-panel">
            <h3>{title}</h3>
            <svg viewBox="0 0 320 130" role="img">
                <polyline
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="4"
                    points={points.join(" ")}
                />
            </svg>
        </div>
    );
}

function BarChart({ title, data }) {
    const rows = data.length ? data : [{ date: "Today", total: 0, failed: 0 }];
    const maxTotal = Math.max(...rows.map((row) => row.total), 1);

    return (
        <div className="chart-panel">
            <h3>{title}</h3>
            <div className="bars">
                {rows.slice(-7).map((row) => (
                    <div
                        key={row.date}
                        className="bar"
                        style={{
                            height: `${Math.max(
                                (row.total / maxTotal) * 100,
                                8
                            )}%`
                        }}
                        title={`${row.date}: ${row.total} attempts, ${row.failed} failed`}
                    />
                ))}
            </div>
        </div>
    );
}

export default Dashboard;
