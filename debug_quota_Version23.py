"""
Run this standalone to see the FULL error message and your exact quota status.
python debug_quota.py
"""
import os
from pathlib import Path

# Load .env
env_path = Path(__file__).resolve().parent / ".env"
if env_path.exists():
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())

from google import genai
from google.genai import types

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

print("Testing gemini-2.0-flash-lite...\n")
try:
    response = client.models.generate_content(
        model="gemini-2.0-flash-lite",
        contents="Say hello in JSON: {\"message\": \"hello\"}",
        config=types.GenerateContentConfig(
            temperature=0.1,
            response_mime_type="application/json",
        )
    )
    print("✓ SUCCESS:", response.text)
except Exception as e:
    print("✗ FULL ERROR:")
    print(repr(e))          # full untruncated error
    print()
    print(str(e))           # full message string