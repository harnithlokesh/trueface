from deepface import DeepFace

print("Loading model...")

embedding = DeepFace.represent(
    img_path="test.jpg",
    model_name="Facenet512",
    enforce_detection=False
)

print("SUCCESS")
print(type(embedding))