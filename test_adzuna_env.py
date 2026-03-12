import os
from pathlib import Path

def load_env():
    here = Path(__file__).resolve().parent
    for folder in [here] + list(here.parents):
        env = folder / ".env"
        if env.exists():
            print(f"✓ Found .env at: {env}")
            for line in env.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip())
            return
    print("❌ .env not found in any parent folder!")
    print("Searched:")
    here = Path(__file__).resolve().parent
    for folder in [here] + list(here.parents):
        print(f"  {folder / '.env'}")

load_env()

app_id  = os.environ.get("ADZUNA_APP_ID", "")
app_key = os.environ.get("ADZUNA_APP_KEY", "")

print(f"\nADZUNA_APP_ID  = '{app_id[:8]}...' ({len(app_id)} chars)" if app_id else "\nADZUNA_APP_ID  = ❌ NOT FOUND")
print(f"ADZUNA_APP_KEY = '{app_key[:8]}...' ({len(app_key)} chars)" if app_key else "ADZUNA_APP_KEY = ❌ NOT FOUND")