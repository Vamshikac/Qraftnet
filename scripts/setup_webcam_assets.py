"""Install pinned, locally served Phase 6 assets without adding them to Git."""

from hashlib import sha256
from io import BytesIO
from pathlib import Path
import tarfile
from urllib.request import urlopen

VENDOR = Path(__file__).resolve().parents[1] / "apps" / "webcam" / "vendor"
RUNTIME = "https://registry.npmjs.org/@mediapipe/tasks-vision/-/tasks-vision-0.10.21.tgz"
MODEL = "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task"
RUNTIME_HASH = "343736570f433c0100ffc360dbe70f09cc502a5fc573f5cd95954692edc9cfde"
MODEL_HASH = "64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff"
FILES = ("vision_bundle.mjs", "wasm/vision_wasm_internal.js", "wasm/vision_wasm_internal.wasm",
         "wasm/vision_wasm_nosimd_internal.js", "wasm/vision_wasm_nosimd_internal.wasm")


def verified_download(url, expected):
    with urlopen(url, timeout=60) as response:
        payload = response.read(40_000_001)
    if len(payload) > 40_000_000 or sha256(payload).hexdigest() != expected:
        raise ValueError("Download size or SHA-256 did not match the pinned asset.")
    return payload


def install():
    runtime = verified_download(RUNTIME, RUNTIME_HASH)
    assets = {"face_landmarker.task": verified_download(MODEL, MODEL_HASH)}
    with tarfile.open(fileobj=BytesIO(runtime), mode="r:gz") as archive:
        for name in FILES:
            with archive.extractfile("package/" + name) as payload:
                assets[name] = payload.read()
    for name, data in assets.items():
        path = VENDOR / name
        path.parent.mkdir(parents=True, exist_ok=True)
        staged = path.with_suffix(path.suffix + ".tmp")
        staged.write_bytes(data)
        staged.replace(path)


if __name__ == "__main__":
    install()
    print("Verified MediaPipe assets installed for local camera processing.")
