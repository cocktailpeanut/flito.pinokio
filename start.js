module.exports = { daemon: true, run: [
  { method: "local.set", params: { port: "{{port}}" } },
  { when: "{{platform === 'darwin'}}", method: "shell.run", params: {
    message: "python tools/setup.py launch --port {{local.port}}",
    on: [{ event: "/STUDIO_READY (http:\\/\\/127\\.0\\.0\\.1:[0-9]+)/", done: true }]
  }},
  { when: "{{platform === 'linux'}}", method: "shell.run", params: {
    conda: { path: "linuxenv", python: "python=3.11" },
    message: "python tools/serve.py --port {{local.port}}",
    on: [{ event: "/STUDIO_READY (http:\\/\\/127\\.0\\.0\\.1:[0-9]+)/", done: true }]
  }},
  { when: "{{platform === 'win32'}}", method: "shell.run", params: {
    conda: { path: "winenv", python: "python=3.11" },
    message: "python tools/serve.py --port {{local.port}}",
    on: [{ event: "/STUDIO_READY (http:\\/\\/127\\.0\\.0\\.1:[0-9]+)/", done: true }]
  }},
  { method: "local.set", params: { url: "http://127.0.0.1:{{local.port}}/studio/" } }
]}
