module.exports = { run: [
  // Stop before installing anything on machines FLiTo cannot run on (see tools/check_gpu.py).
  { when: "{{platform !== 'darwin'}}", method: "shell.run", params: {
    message: "python tools/check_gpu.py",
    on: [{ event: "/FLITO_GPU_(OK|NOGPU|DRIVER|OLD|VRAM)/", kill: true }]
  }},
  { when: "{{platform !== 'darwin' && input && input.event && input.event[1] !== 'OK'}}", method: "notify", params: {
    type: "error",
    html: "<b>FLiTo cannot run on this computer, so the install was stopped. Nothing was installed.</b><br>{{({ NOGPU: 'No NVIDIA GPU was found.', DRIVER: 'The NVIDIA driver is too old. Update it (R570 or newer) and try again.', OLD: 'This GPU is too old. FLiTo needs an NVIDIA RTX 30 series / Ampere GPU or newer (compute capability 8.0+); cards such as the T4, V100 and RTX 20 series are not supported.', VRAM: 'This GPU does not have enough memory. FLiTo needs about 12 GB.' })[input.event[1]]}}<br>Details are in the terminal."
  }, next: null },
  { method: "shell.run", params: { message: "python tools/setup.py prepare" } },
  { method: "shell.run", params: { message: "npm ci --no-audit --no-fund" } },
  { when: "{{platform === 'darwin'}}", method: "shell.run", params: {
    message: "python tools/setup.py unix"
  }},
  // Linux installs prebuilt wheels into its own conda env instead of compiling upstream's CUDA extensions.
  { when: "{{platform === 'linux'}}", method: "shell.run", params: {
    conda: { path: "linuxenv", python: "python=3.11" },
    message: "python tools/setup.py linux"
  }},
  { when: "{{platform === 'win32'}}", method: "shell.run", params: {
    conda: { path: "winenv", python: "python=3.11" },
    message: "python tools/setup.py windows"
  }},
]}
