import os
from dotenv import load_dotenv
import cloudinary
import cloudinary.api

load_dotenv(override=True)

cloudinary.config(
    cloud_name=os.getenv("CLOUDINARY_CLOUD_NAME", "").strip(),
    api_key=os.getenv("CLOUDINARY_API_KEY", "").strip(),
    api_secret=os.getenv("CLOUDINARY_API_SECRET", "").strip(),
    secure=True
)

print("Cloud name:", cloudinary.config().cloud_name)
print("API key:", cloudinary.config().api_key)
print("Secret length:", len(cloudinary.config().api_secret or ""))

try:
    result = cloudinary.api.ping()
    print("SUCCESS:", result)

except Exception as e:
    print("FAILED:", type(e).__name__)
    print("ERROR:", e)