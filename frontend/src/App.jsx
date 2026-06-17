import { useState } from "react";

import Login from "./pages/login";
import Dashboard from "./pages/dashboard";
import Enroll from "./pages/enroll";
import Verify from "./pages/verify";
import History from "./pages/history";
import Profile from "./pages/profile";

function App() {

    const token =
        localStorage.getItem("token");

    const [page, setPage] =
        useState("dashboard");

    if (!token) {
        return <Login />;
    }

    return (
        <div>

            <button onClick={() => setPage("dashboard")}>
                Dashboard
            </button>

            <button onClick={() => setPage("enroll")}>
                Enroll
            </button>

            <button onClick={() => setPage("verify")}>
                Verify
            </button>

            <button onClick={() => setPage("history")}>
                History
            </button>

            <button onClick={() => setPage("profile")}>
                Profile
            </button>

            <button
                onClick={() => {

                    localStorage.removeItem(
                        "token"
                    );

                    window.location.reload();

                }}
            >
                Logout
            </button>

            <hr />

            {page === "dashboard" && (
                <Dashboard
                    setPage={setPage}
                />
            )}

            {page === "enroll" && (
                <Enroll />
            )}

            {page === "verify" && (
                <Verify />
            )}

            {page === "history" && (
                <History />
            )}

            {page === "profile" && (
                <Profile />
            )}

        </div>
    );
}

export default App;