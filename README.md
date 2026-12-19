# FLiTo

[![Pinokio](https://img.shields.io/badge/Pinokio-1--click_launcher-ffffff?style=flat-square&labelColor=000000)](https://pinokio.co)
![Platforms](https://img.shields.io/badge/runs_on-macOS_%C2%B7_Linux_%C2%B7_Windows-ffffff?style=flat-square&labelColor=000000&logo=apple&logoColor=white)
[![Model license](https://img.shields.io/badge/model-research_only-ffffff?style=flat-square&labelColor=000000)](https://github.com/apple-aiml-research/ml-flito/blob/main/LICENSE_MODEL)
[![Upstream](https://img.shields.io/badge/upstream-apple--aiml--research%2Fml--flito-ffffff?style=flat-square&labelColor=000000&logo=github&logoColor=white)](https://github.com/apple-aiml-research/ml-flito)
[![License](https://img.shields.io/badge/launcher-MIT-ffffff?style=flat-square&labelColor=000000)](LICENSE)

A minimal local image-to-3D research canvas with a Pinokio 8 one-click launcher. It uses Apple's real [FLiTo](https://github.com/apple-aiml-research/ml-flito) model, not a remote API.

**Research use only.** Apple releases the FLiTo weights under a [research-only model agreement](https://github.com/apple-aiml-research/ml-flito/blob/main/LICENSE_MODEL) which excludes commercial product development and other commercial uses. Read and accept the upstream terms before starting the app. This project is unofficial and is not endorsed by Apple. Code and weights are downloaded directly from their original sources during install/start; nothing is bundled here. The default background remover is U2-Net rather than the gated BRIA model.

## Run in Pinokio

1. Clone this repository into the `api` folder of your Pinokio home. Pinokio's **Settings** shows where the home folder is; it is `~/pinokio` by default.
   ```bash
   git clone https://github.com/cocktailpeanut/flito.pinokio.git ~/pinokio/api/flito
   ```
   On Windows, clone into `<Pinokio home>\api\flito` the same way.
2. Open or refresh Pinokio and choose **FLiTo → Install**.
3. When installation completes, click **Start**. The first start downloads the model and warms it up, which can take a while. Click **Open FLiTo** when it appears.

Install creates an isolated runtime, checks GPU availability, installs the browser dependencies, and clones a pinned upstream revision (commit `cbdd9908585873f54b64ce175fd70406ee18fa3c`). It does not run any training. On a Mac it also builds Apple's optional Metal FlexGEMM when Xcode's Metal Toolchain is present, which speeds up SDF meshes; without it meshes use the slower PyTorch path and Install still succeeds.

**Update** pulls the latest launcher from this repository (`git pull --ff-only`) and reinstalls the pinned runtime. **Reset runtime** removes the Python/runtime and Node dependencies, not projects, generated assets, downloaded upstream source, or the model checkpoint directory. Stop the app before using Update or Reset.

## Platform support

| Platform | Backend | Status |
| --- | --- | --- |
| Apple Silicon, macOS 14+ | MLX/PyTorch MPS + Metal FlexGEMM, Apple's pinned Pixi environment | Official upstream path; installed and run through Pinokio on an M1 Max (64 GB): about 9 s per image (1-step) and 20–30 s per SDF mesh |
| Linux x86-64 + NVIDIA | PyTorch CUDA 12.8 from prebuilt wheels, Pinokio Conda Python 3.11 (`linuxenv`) | No CUDA extensions are compiled (upstream's setup compiles them for an hour or more); actual install and GPU inference untested |
| Windows 10/11 x64 + NVIDIA | Native PyTorch CUDA 12.8, Pinokio Conda Python 3.11 | Experimental port; installed and run through Pinokio on Windows 11 with an RTX A4500 (20 GB): about 2 s per image (1-step) and 4–6 s per SDF mesh |

Prerequisites:
- A current Pinokio 8 installation and Git/Node supplied by Pinokio.
- macOS: Apple Silicon; Xcode Command Line Tools (`xcode-select --install` if missing). Optional, for faster SDF meshes: Xcode's Metal Toolchain (included with full Xcode, or `xcodebuild -downloadComponent MetalToolchain`), then Reinstall.
- Linux: NVIDIA driver R570 or newer; glibc 2.35+ (Ubuntu 22.04 or newer). Install may ask for sudo to install the system libraries upstream's setup lists (headless Open3D). Instead of upstream's `env/setup.sh`, which compiles nvdiffrast, flash-attn, PyTorch3D, Kaolin, torchsparse and fused-ssim, `tools/install_linux.py` installs prebuilt wheels for torch 2.9.1 + CUDA 12.8: nvdiffrast (the commit upstream pins) and PyTorch3D from MiroPsota/torch_packages_builder, flash-attn from mjun0812/flash-attention-prebuild-wheels, and the same Kaolin stand-in as Windows. torchsparse and fused-ssim are skipped (the demo uses spconv; fused-ssim only serves evaluation scripts), and SPZ is built best effort (the Studio saves PLY). `torch.compile` is off, as on Windows.
- Windows: NVIDIA CUDA-compatible driver, Visual Studio 2022 Build Tools with Desktop development with C++ and the Windows SDK. The launcher attempts to reuse CUDA 12.8 or install it in its isolated conda environment. If the toolkit installation fails, install CUDA Toolkit 12.8 manually and retry. Windows installs prebuilt wheels for PyTorch3D (community build) and SPZ (`wheels/`, built from upstream commit 8551739), and a small stand-in for Kaolin (`tools/kaolin_shim/`) since FLiTo only uses its `check_tensor` helper, as on macOS. No Docker/WSL. RTX 30/40 series are the initial test target; RTX 50 series need additional FlashAttention support and may be harder to build.
- NVIDIA GPU (Windows and Linux): RTX 30 series / Ampere or newer (compute capability 8.0+), such as RTX 30/40/50, RTX A-series, A10, L4, A100 and H100. Older cards (T4, V100, RTX 20 series, GTX) are not supported: FLiTo runs in bfloat16 and its attention kernels need 8.0+. GPU memory (see [GPU memory](#gpu-memory)): 16 GB or more recommended, 12 GB minimum. Install checks both first (`tools/check_gpu.py`) and stops with a message, before downloading anything, on a machine that does not qualify.
- Disk: upstream model assets total about 8 GB before environment and CUDA compile caches (this app uses U2-Net instead of BRIA). Allow ample extra free disk space for package builds. Each generation also keeps its PLY (100–200 MB) in `app/results/viewer_assets`.
- WebGL 2 browser with GPU acceleration.

### GPU memory

Apple has not published a minimum. Measured on Windows with a 20 GB RTX A4500, as PyTorch memory (CUDA itself adds about 0.5–1 GB, and the desktop uses more if the card drives your display):

| Step | FlexiCubes on GPU | FlexiCubes on CPU |
| --- | --- | --- |
| Models loaded | 8.3 GB | 8.3 GB |
| Generating | 8.7 GB | 8.7 GB |
| SDF mesh | 11.0–12.2 GB | 9.6–10.2 GB |

The launcher picks settings from the card's memory, so nothing needs to be configured:

| Card | Background removal | FlexiCubes (SDF mesh) | Status |
| --- | --- | --- | --- |
| 20 GB or more | GPU (about 1 GB, 0.08 s per image) | GPU | Tested (20 GB) |
| 16 GB | CPU (about 0.5 s more per image) | GPU | Simulated with a memory cap |
| 12 GB | CPU | CPU (meshes 2–3 s slower) | Simulated with a memory cap; not tried on a real 12 GB card |
| Under 12 GB | — | — | Install stops (the models alone take about 8.3 GB; a 9 GB cap failed at startup) |

Without these settings a 12 GB card can generate but not make meshes, since the default mesh step needs up to about 12 GB on its own. Cards under about 12 GB cannot be helped this way: FLiTo's models need about 8.3 GB just to load and must stay on the GPU.

Close other GPU-heavy apps while using FLiTo. When GPU memory runs out, Windows moves it into system RAM instead of failing, and generation slows to a crawl.

## Use

- Drop one or many PNG/JPEG/WebP images onto the viewport, or click Add image. Images are queued, and results appear as actual independently manipulable Gaussian splats.
- Click an object or choose it from the object list. Use move/rotate/scale gizmos or numerical fields; W/E/R switch modes, F frames selected objects or the scene. Delete removes a selected object. Each model is automatically sized and placed on the ground; dragging several images spaces them apart.
- Create GLB mesh decodes the selected object's tokens using the upstream SDF decoder. Toggle between the splat and mesh. Download PLY or download the individual GLB.
- Export GLB converts any objects that still need a mesh and generates one GLB containing their positions, rotations, and scales. Individual asset downloads retain upstream object coordinates; the scene export includes the canvas transforms.
- The current scene auto-saves to `projects/scene.json`. Generated PLYs/GLBs persist in `projects/assets/` and locally generated mesh tokens in `projects/tokens/`, so changing the server port does not lose the canvas. Save scene exports a small JSON manifest referring to those files; to move to another machine, copy the complete `projects` folder as well.
- New scene clears the canvas without deleting generated files. Delete old files manually from `projects` only if you no longer need them.
- FLiTo's default one-step model is intended for quick prototyping. The SDF mesh is vertex-colored, not a production-ready UV/PBR asset. Humans/animals and cluttered images may be poor. The app does not enable Apple's experimental PBR decoder.

After startup, all UI code and rendering dependencies are served locally. The server listens on loopback only; there are no cloud generation calls. The initial model download needs internet access.

## API

FLiTo runs Apple's own demo server, so scripts can use the same endpoints as the web app. Start FLiTo in Pinokio first. The server's address is the one **Open FLiTo** opens, without `/studio/`. The examples below use `http://127.0.0.1:42003`: change the port to yours, which Pinokio picks at each start. Each example turns `photo.png` into `object.ply` (a Gaussian splat) and `object.glb` (a mesh).

| Endpoint | What it does |
| --- | --- |
| `GET /health` | `status` is `"healthy"` once the model is loaded, `"starting"` before that. |
| `GET /models` | The loaded model (`model_id` `"a"`) and its default settings: `default_sampling_steps`, `default_cfg_scale`, `default_inference_mode`, `default_ode_sampling_method`. |
| `POST /preprocess` | Form upload. `image`: the picture file. Optional: `remove_bg` and `crop`, both `"true"` by default. Returns `preprocess_id`, and the prepared image as a base64 PNG in `image_base64`. |
| `POST /generate-stream` | Form fields: `preprocess_id`, `model_ids` (`"a"`), `compress_spz` (`"false"` for a PLY), and `sampling_steps_by_model`, `cfg_scale_by_model`, `inference_mode_by_model`, `ode_sampling_method_by_model`, each a JSON object from model id to that setting, such as `{"a": 1}`. Streams events; the `complete` event carries `result_id` and `ply_filename`. |
| `POST /decode-sdf-mesh-stream` | Form fields: `result_id`, `model_id` (`"a"`), optional `colour`: `"gaussians"` (the default) colors the mesh's vertices, `"none"` leaves it plain. Streams events; the `complete` event carries `glb_filename`. |
| `GET /assets/<filename>` | Downloads a generated PLY or GLB. |

The streaming endpoints send server-sent events: each event is a line `data: {...}` followed by a blank line. Its `type` is `progress` (with `step` and `progress` from 0 to 100), `complete`, or `error` (with `message`). On an M1 Max a generation takes about 9 s and a mesh 20–30 s. This launcher saves every generation's tokens in `projects/tokens/`, so a `result_id` still makes a mesh after a restart. The `/studio/api/...` routes belong to the web app and may change.

### curl

Uses [jq](https://jqlang.org) to read the JSON replies.

```bash
BASE=http://127.0.0.1:42003

# 1. Upload an image. The server removes the background and crops it.
PRE=$(curl -s -F image=@photo.png -F remove_bg=true "$BASE/preprocess" | jq -r .preprocess_id)

# 2. Generate a Gaussian splat, using the defaults /models reports for FLiTo's 1-step model.
DONE=$(curl -sN "$BASE/generate-stream" \
  -F preprocess_id="$PRE" -F model_ids=a -F compress_spz=false \
  -F 'sampling_steps_by_model={"a": 1}' -F 'cfg_scale_by_model={"a": 1.0}' \
  -F 'inference_mode_by_model={"a": "meanflow"}' -F 'ode_sampling_method_by_model={"a": "euler"}' \
  | grep '"type": "complete"' | sed 's/^data: //')
curl -s -o object.ply "$BASE/assets/$(jq -r .ply_filename <<< "$DONE")"

# 3. Optional: turn it into a vertex-colored GLB mesh.
MESH=$(curl -sN "$BASE/decode-sdf-mesh-stream" \
  -F result_id="$(jq -r .result_id <<< "$DONE")" -F model_id=a -F colour=gaussians \
  | grep '"type": "complete"' | sed 's/^data: //')
curl -s -o object.glb "$BASE/assets/$(jq -r .glb_filename <<< "$MESH")"
```

### Python

Uses [requests](https://requests.readthedocs.io) (`pip install requests`).

```python
import json
import requests

BASE = "http://127.0.0.1:42003"


def run(path, fields):
    """POST a form to a streaming endpoint, print its progress and return the "complete" event."""
    with requests.post(BASE + path, data=fields, stream=True) as response:
        response.raise_for_status()
        for line in response.iter_lines(decode_unicode=True):
            if not line or not line.startswith("data:"):
                continue
            event = json.loads(line[5:])
            if event["type"] == "error":
                raise RuntimeError(event["message"])
            if event["type"] == "progress":
                print(event.get("step"), event.get("progress"))
            if event["type"] == "complete":
                return event
    raise RuntimeError("the stream ended without a result")


def download(filename, path):
    with requests.get(f"{BASE}/assets/{filename}", stream=True) as response:
        response.raise_for_status()
        with open(path, "wb") as f:
            for chunk in response.iter_content(1 << 20):
                f.write(chunk)


model = requests.get(BASE + "/models").json()["models"][0]
model_id = model["model_id"]


def setting(key):
    return json.dumps({model_id: model[key]})


# 1. Upload an image. The server removes the background and crops it.
with open("photo.png", "rb") as image:
    pre = requests.post(BASE + "/preprocess", files={"image": image}, data={"remove_bg": "true"}).json()

# 2. Generate a Gaussian splat with the model's default settings.
done = run("/generate-stream", {
    "preprocess_id": pre["preprocess_id"],
    "model_ids": model_id,
    "compress_spz": "false",
    "sampling_steps_by_model": setting("default_sampling_steps"),
    "cfg_scale_by_model": setting("default_cfg_scale"),
    "inference_mode_by_model": setting("default_inference_mode"),
    "ode_sampling_method_by_model": setting("default_ode_sampling_method"),
})
download(done["ply_filename"], "object.ply")

# 3. Optional: turn it into a vertex-colored GLB mesh.
mesh = run("/decode-sdf-mesh-stream", {"result_id": done["result_id"], "model_id": model_id, "colour": "gaussians"})
download(mesh["glb_filename"], "object.glb")
```

### JavaScript

For Node 18 or newer: save it as `flito.mjs` and run `node flito.mjs`.

```javascript
import { readFile, writeFile } from "node:fs/promises";

const BASE = "http://127.0.0.1:42003";

// POST a form to a streaming endpoint, log its progress and return the "complete" event.
async function run(path, body) {
  const response = await fetch(BASE + path, { method: "POST", body });
  if (!response.ok) throw new Error(`${response.status} ${await response.text()}`);
  const decoder = new TextDecoder();
  let buffer = "";
  for await (const chunk of response.body) {
    buffer += decoder.decode(chunk, { stream: true });
    const events = buffer.split("\n\n");
    buffer = events.pop();
    for (const text of events) {
      if (!text.startsWith("data:")) continue;
      const event = JSON.parse(text.slice(5));
      if (event.type === "error") throw new Error(event.message);
      if (event.type === "progress") console.log(event.step, event.progress);
      if (event.type === "complete") return event;
    }
  }
  throw new Error("the stream ended without a result");
}

async function download(filename, path) {
  const response = await fetch(`${BASE}/assets/${filename}`);
  if (!response.ok) throw new Error(`${response.status} ${filename}`);
  await writeFile(path, Buffer.from(await response.arrayBuffer()));
}

function form(fields) {
  const body = new FormData();
  for (const [key, value] of Object.entries(fields)) body.append(key, value);
  return body;
}

const { models: [model] } = await (await fetch(BASE + "/models")).json();
const id = model.model_id;
const setting = key => JSON.stringify({ [id]: model[key] });

// 1. Upload an image. The server removes the background and crops it.
const upload = form({ remove_bg: "true" });
upload.append("image", new Blob([await readFile("photo.png")]), "photo.png");
const pre = await (await fetch(BASE + "/preprocess", { method: "POST", body: upload })).json();

// 2. Generate a Gaussian splat with the model's default settings.
const done = await run("/generate-stream", form({
  preprocess_id: pre.preprocess_id,
  model_ids: id,
  compress_spz: "false",
  sampling_steps_by_model: setting("default_sampling_steps"),
  cfg_scale_by_model: setting("default_cfg_scale"),
  inference_mode_by_model: setting("default_inference_mode"),
  ode_sampling_method_by_model: setting("default_ode_sampling_method"),
}));
await download(done.ply_filename, "object.ply");

// 3. Optional: turn it into a vertex-colored GLB mesh.
const mesh = await run("/decode-sdf-mesh-stream", form({ result_id: done.result_id, model_id: id, colour: "gaussians" }));
await download(mesh.glb_filename, "object.glb");
```

## Implementation

- Upstream FastAPI model process, including `/models`, `/preprocess`, `/generate-stream` and `/decode-sdf-mesh-stream`. The web app mounts on that same process; no second model server, proxy or duplicated model implementation.
- Three.js 0.178.0 + Spark 0.1.10; both are installed from the pinned npm lockfile. Spark renders actual 3D Gaussian assets in one combined scene.
- Pinokio exposes URL readiness only after the listener starts. Runtime import/GPU checks must pass before Install reports successful completion.
- Model/token persistence wraps the pinned upstream implementation and is intentionally version-specific.

## Tests and limitations

The delivered UI was exercised using Chromium and a local **synthetic** FastAPI fixture that implements the upstream request and streaming response shapes. The test covers adding/rendering two actual PLY splat objects, naming and transforms, individual GLB decode/download, toggling display, combined GLB export and its scene nodes, disk persistence in a fresh browser context, save/reopen, and deletion. The fixture does not perform AI inference. The source and installer scripts are syntax checked; the launcher menu state and readiness regex are unit tested.

On macOS (M1 Max, macOS 27.2) Install, Start, generation, SDF mesh decoding and asset persistence were run through Pinokio with the real model. On Windows 11 with an RTX A4500 (20 GB), Install, Start, generation and SDF mesh decoding were run through Pinokio with the real model, and the memory figures above were measured there; smaller cards were simulated by capping PyTorch's memory. The wheel-based Linux install was **not** run on hardware yet: every pinned package was checked to have a Linux x86-64 Python 3.11 wheel, but installing and generating on Linux are untested. Native Windows installation is a best-effort port, not a validated supported platform. If install fails, capture the Pinokio Terminal log, particularly the failing extension and CUDA/PyTorch versions.

For reproducing the mock test without a model:
```sh
npm ci
python -m pip install fastapi uvicorn python-multipart pillow playwright
python -m playwright install chromium
# terminal 1
python tests/mock_server.py
# terminal 2
python tests/test_ui.py
node tests/test_launcher.cjs
```

Use CHROMIUM_EXECUTABLE to select an installed Chromium binary if needed. The test server is intentionally separate and is never started by Pinokio.

## License

The launcher code in this repository is under the [MIT License](LICENSE). It does not cover Apple's FLiTo code or model weights, which Install downloads from Apple's repository under Apple's own terms: the [code license](https://github.com/apple-aiml-research/ml-flito/blob/main/LICENSE) and the research-only [model license](https://github.com/apple-aiml-research/ml-flito/blob/main/LICENSE_MODEL).
