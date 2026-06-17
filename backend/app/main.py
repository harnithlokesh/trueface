from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.database.database import engine
from app.database.base import Base

from app.api.users import router as users_router
from app.api.face import router as face_router

import app.models


Base.metadata.create_all(bind=engine)

with engine.begin() as connection:
    connection.execute(
        text(
            "ALTER TABLE users "
            "ADD COLUMN IF NOT EXISTS face_enrolled "
            "BOOLEAN NOT NULL DEFAULT FALSE"
        )
    )

app = FastAPI(
    title="TrueFace API",
    version="1.0.0",
    redirect_slashes=False
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
        "http://localhost:8001",
        "http://127.0.0.1:8001"
    ],
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d+)?",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)   

app.include_router(users_router)
app.include_router(face_router)


@app.get("/")
def root():
    return {
        "message": "TrueFace Backend Running"
    }
