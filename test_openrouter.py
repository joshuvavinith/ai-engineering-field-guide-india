import os
from pathlib import Path
import requests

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
key = os.environ.get("OPENROUTER_API_KEY", "")

# Try multiple free models
MODELS = [
    "meta-llama/llama-3.3-70b-instruct:free",
    "meta-llama/llama-3.1-8b-instruct:free",
    "mistralai/mistral-7b-instruct:free",
    "google/gemini-2.0-flash-exp:free",
    "google/gemma-3-27b-it:free",
    "deepseek/deepseek-r1-zero:free",
    "qwen/qwen2.5-72b-instruct:free",
]

for model in MODELS:
    print(f"Testing {model}...", end=" ", flush=True)
    try:
        response = requests.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {key}",
                "Content-Type":  "application/json",
            },
            json={
                "model":    model,
                "messages": [{"role": "user", "content": 'Return this JSON: {"status": "ok"}'}],
                "response_format": {"type": "json_object"},
            },
            timeout=30,
        )
        data = response.json()
        if "choices" in data:
            print(f"✓ WORKS → {data['choices'][0]['message']['content'][:40]}")
            break   # stop at first working model
        else:
            print(f"✗ {data.get('error', {}).get('message', '')[:60]}")
    except Exception as e:
        print(f"✗ {str(e)[:60]}")