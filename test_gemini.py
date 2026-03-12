import os
from pathlib import Path

def load_env():
    here = Path(__file__).resolve().parent
    for folder in [here] + list(here.parents):
        env = folder / ".env"
        if env.exists():
            for line in env.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip())
            return

load_env()

from google import genai
from google.genai import types as genai_types

key = os.environ.get("GEMINI_API_KEY", "")
client = genai.Client(api_key=key)

# Step 1 — List all available models
print("── Available models ──────────────────────────────────")
for m in client.models.list():
    print(f"  {m.name}")

print()

# Step 2 — Try exact model names
MODELS = [
    "gemini-1.5-flash-latest",
    "gemini-1.5-flash-002",
    "gemini-1.5-flash-001",
    "gemini-1.5-pro-latest",
    "gemini-1.5-pro-002",
    "gemini-2.0-flash-lite",
    "gemini-2.0-flash-lite-001",
]

print("── Testing models ────────────────────────────────────")
for model in MODELS:
    print(f"Testing {model}...", end=" ", flush=True)
    try:
        response = client.models.generate_content(
            model=model,
            contents='Return this JSON: {"status": "ok"}',
            config=genai_types.GenerateContentConfig(
                temperature=0.1,
                response_mime_type="application/json",
            ),
        )
        print(f"✓ WORKS → {response.text[:50]}")
    except Exception as e:
        print(f"✗ {str(e)[:80]}")