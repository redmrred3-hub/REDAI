# 📋 Kaggle Launcher v3 — Handles Divergent Branches

```python
# ─── RED AI CORE — Kaggle Launcher (v3: Force Sync) ───
import subprocess, sys, os, threading, time

REPO_URL = "https://github.com/redmrred3-hub/REDAI.git"
REPO_DIR = "/kaggle/working/REDAI"

# 1. Clone / force-sync repo (handles divergent branches)
print("📥 Cloning/force-syncing repo...")
if not os.path.isdir(REPO_DIR):
    subprocess.run(["git", "clone", REPO_URL, REPO_DIR], check=True)
else:
    # Force reset to remote main (handles divergent branches from force push)
    subprocess.run(["git", "-C", REPO_DIR, "fetch", "origin"], check=True)
    subprocess.run(["git", "-C", REPO_DIR, "reset", "--hard", "origin/main"], check=True)
    subprocess.run(["git", "-C", REPO_DIR, "clean", "-fd"], check=True)

# 2. Auto-discover project root (where core/ or red_ai/ exists)
def find_project_root(base):
    for root, dirs, files in os.walk(base):
        if "core" in dirs and "engines" in dirs:
            return root
        if "red_ai" in dirs and "engines" in dirs:
            return root
    return base

project_root = find_project_root(REPO_DIR)
os.chdir(project_root)
sys.path.insert(0, project_root)

print(f"📁 Project root: {project_root}")
print(f"📂 Contents: {os.listdir(project_root)}")

# 3. Install deps (preserves Kaggle's CUDA torch)
req_candidates = [
    os.path.join(project_root, "requirements-kaggle.txt"),
    os.path.join(project_root, "requirements.txt"),
]
req_file = next((f for f in req_candidates if os.path.isfile(f)), None)
if not req_file:
    raise FileNotFoundError("No requirements file found!")

print(f"📦 Installing from: {req_file}")
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-r", req_file], check=True)

# 4. Symlink Hunyuan3D dataset
DATASET_ROOT = "/kaggle/input/volo000/red-ai-hunyuan3d-2-1-models"
LOCAL_DATA = os.path.join(project_root, "data")
os.makedirs(LOCAL_DATA, exist_ok=True)

linked = []
for item in ["Hunyuan3D-2.1", "hunyuan3d-dit-v2-1", "hy3dpaint"]:
    src = os.path.join(DATASET_ROOT, item)
    dst = os.path.join(LOCAL_DATA, item)
    if os.path.exists(src) and not os.path.exists(dst):
        os.symlink(src, dst)
        linked.append(item)
print(f"🔗 Linked dataset items: {linked if linked else 'already linked or not in dataset'}")

# 5. Quick health check
print("\n🔍 Running health check...")
from core import get_core
core = get_core()
diag = core.diagnostics()
i23d = core.image_to_3d.availability()
paint = core.texture.hunyuan_paint_status()

print("=== RED AI HEALTH CHECK ===")
gpu = diag['gpu']
print(f"Env: {diag['environment']} | GPU: {gpu.get('primary_gpu')} (CUDA: {gpu.get('cuda_available')}) | VRAM: {gpu.get('free_vram_gb',0):.2f}GB")
neural_ready = all([i23d['cuda_available'], i23d['dataset'], i23d['shape_checkpoint'], i23d['shape_config'], i23d['source_repo']])
print(f"Neural 3D (Hunyuan3D-2.1): {'✅ READY' if neural_ready else '❌ MISSING'}")
if not neural_ready:
    for k, v in i23d.items():
        if not v and k in ('dataset', 'shape_checkpoint', 'shape_config', 'source_repo'):
            print(f"  Missing: {k}")
print(f"Hunyuan3D-Paint: {'✅ READY' if paint['available'] else '⚠️ FALLBACK (procedural PBR)'}")
if not paint['available']:
    for r in paint['blocking_reasons']: print(f"  - {r}")

# 6. Launch Studio with public Gradio tunnel
print("\n🚀 Starting RED AI Studio... (public URL prints below)")
from browser.server import launch_studio_server

def run_server():
    launch_studio_server(host="0.0.0.0", port=7860, share=True, mount_gradio=True)

threading.Thread(target=run_server, daemon=True).start()

print("📍 Local: http://127.0.0.1:7860")
print("🌍 Public URL will appear above as: 'Running on public URL: https://xxxxx.gradio.live'")
print("⏳ Keep this cell running. Open the public URL in a new tab.")

try:
    while True: time.sleep(60)
except KeyboardInterrupt:
    core.shutdown()
    print("\n🛑 Stopped.")
```

---

## 🔧 Key Fix in v3

| Problem | Fix |
|---------|-----|
| `git pull` fails with "divergent branches" (from force push) | Uses `git fetch origin` + `git reset --hard origin/main` + `git clean -fd` to force-sync to remote |

---

## ▶️ Run This in a Fresh Kaggle Cell

Replace your previous cell with this v3 version. It will:
1. **Force-sync** to the latest `origin/main` (handles the force push)
2. **Auto-discover** project root
3. **Install** requirements
4. **Link** dataset
5. **Health check** + **Launch studio** with public URL