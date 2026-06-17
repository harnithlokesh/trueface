import { useState } from "react";
import api from "../services/api";

function Login() {
    const [email, setEmail] = useState("");
    const [username, setUsername] = useState("");
    const [password, setPassword] = useState("");
    const [message, setMessage] = useState("");
    const [isRegistering, setIsRegistering] = useState(false);

    const handleLogin = async () => {
        try {
            setMessage("");

            const response = await api.post("/users/login", {
                email,
                password
            });

            localStorage.setItem(
                "token",
                response.data.access_token
            );

            window.location.reload();
        } catch (error) {
            setMessage(error.response?.data?.detail || "Login failed");
        }
    };

    const handleRegister = async () => {
        try {
            setMessage("");

            const response = await api.post("/users/register", {
                email,
                username,
                password
            });

            localStorage.setItem(
                "token",
                response.data.access_token
            );

            window.location.reload();
        } catch (error) {
            setMessage(error.response?.data?.detail || "Registration failed");
        }
    };

    return (
        <div>
            <h1>
                {isRegistering ? "Create TrueFace Account" : "TrueFace Login"}
            </h1>

            <input
                type="email"
                placeholder="Email"
                value={email}
                onChange={(e) =>
                    setEmail(e.target.value)
                }
            />

            <br />
            <br />

            {isRegistering && (
                <>
                    <input
                        type="text"
                        placeholder="Username"
                        value={username}
                        onChange={(e) =>
                            setUsername(e.target.value)
                        }
                    />

                    <br />
                    <br />
                </>
            )}

            <input
                type="password"
                placeholder="Password"
                value={password}
                onChange={(e) =>
                    setPassword(e.target.value)
                }
            />

            <br />
            <br />

            <button onClick={isRegistering ? handleRegister : handleLogin}>
                {isRegistering ? "Register" : "Login"}
            </button>

            <button
                type="button"
                onClick={() => {
                    setMessage("");
                    setIsRegistering(!isRegistering);
                }}
            >
                {isRegistering ? "Back to login" : "Create account"}
            </button>

            <p>{message}</p>
        </div>
    );
}

export default Login;
