"""Install the prebuilt M05b facade mesh into a fresh checkout."""
from pathlib import Path
import hashlib
import lzma
import subprocess
import tempfile

root = Path(__file__).resolve().parents[3]
target = root / "world/buildings/generated/m02/facades.glb"
digest = "87ed0e2ed6ca455728ac5dc2fa1481db260ff15ca3bc88ecf5122075b8a4720a"
if target.exists() and hashlib.sha256(target.read_bytes()).hexdigest() == digest:
    print("M05b already installed")
    raise SystemExit(0)
if target.exists() and subprocess.run(["git","diff","--quiet","HEAD","--",str(target)],cwd=root).returncode:
    raise SystemExit("Preserve your local facades.glb changes before installing.")
data = lzma.decompress(Path(__file__).with_name("facades.glb.xz").read_bytes())
if hashlib.sha256(data).hexdigest() != digest:
    raise SystemExit("Invalid facade archive")
with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as tmp:
    tmp.write(data)
Path(tmp.name).replace(target)
print("Installed M05b facades")
