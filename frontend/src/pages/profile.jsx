import { useEffect, useState } from "react";
import api from "../services/api";

function Profile() {
    const [profile, setProfile] = useState(null);
    const [error, setError] = useState("");

    useEffect(() => {
        const loadProfile = async () => {
            try {
                const response = await api.get("/users/profile");
                setProfile(response.data);
            } catch (error) {
                console.log(error);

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
            <h1>User Profile</h1>
            <p>Username: {profile.username}</p>
            <p>Email: {profile.email}</p>
            <p>Face Enrolled: {profile.face_enrolled ? "Yes" : "No"}</p>
            <p>Total Verifications: {profile.total_verifications}</p>
            <p>Successful: {profile.successful_verifications}</p>
            <p>Failed: {profile.failed_verifications}</p>
        </div>
    );
}

export default Profile;
