import axios from "axios";

const api = axios.create({
    baseURL: import.meta.env.VITE_API_URL || "http://127.0.0.1:8001"
});

api.interceptors.request.use((config) => {
    const token = localStorage.getItem("token");
    const url = config.url || "";
    const isAuthEndpoint =
        url.includes("/users/login") ||
        url.includes("/users/register") ||
        url.includes("/users/token");

    if (token && !isAuthEndpoint) {
        config.headers.Authorization = `Bearer ${token}`;
    }

    return config;
});

api.interceptors.response.use(
    (response) => response,
    (error) => {
        if (error.response?.status === 401) {
            localStorage.removeItem("token");
        }

        return Promise.reject(error);
    }
);

export default api;
