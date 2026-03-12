"""
Run this to see every model your API key has access to.
python check_models.py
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

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

print("Models available for your API key:\n")
for model in client.models.list():
    print(f"  {model.name}")