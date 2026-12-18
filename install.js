module.exports = { run: [
  { method: "shell.run", params: { message: "python tools/setup.py prepare" } },
  { method: "shell.run", params: { message: "npm ci --no-audit --no-fund" } },
  { when: "{{platform === 'darwin' || platform === 'linux'}}", method: "shell.run", params: {
    message: "python tools/setup.py unix"
  }},
  { when: "{{platform === 'win32'}}", method: "shell.run", params: {
    conda: { path: "winenv", python: "python=3.11" },
    message: "python tools/setup.py windows"
  }},
]}
