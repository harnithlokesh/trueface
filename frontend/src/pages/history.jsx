import { useEffect, useState } from "react";
import api from "../services/api";

function History() {
    const [logs, setLogs] = useState([]);
    const [error, setError] = useState("");

    useEffect(() => {
        const loadHistory = async () => {
            try {
                const response = await api.get("/face/history");
                setLogs(response.data);
            } catch (error) {
                console.log(error);

                setError(
                    error.response?.data?.detail ||
                    "Unable to load verification history"
                );
            }
        };

        loadHistory();
    }, []);

    return (
        <div>
            <h1>Verification History</h1>

            {error && <p>{error}</p>}

            {!error && logs.length === 0 && (
                <p>No verification logs found</p>
            )}

            {logs.map((log) => (
                <div
                    key={log.id}
                    style={{
                        border: "1px solid gray",
                        padding: "10px",
                        marginBottom: "10px"
                    }}
                >
                    <h3>{log.verified ? "VERIFIED" : "FAILED"}</h3>
                    <p>Similarity: {log.similarity}</p>
                    <p>
                        Time: {new Date(log.created_at).toLocaleString()}
                    </p>
                </div>
            ))}
        </div>
    );
}

export default History;
