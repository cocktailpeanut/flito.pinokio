module.exports = { run: [
  { when: "{{exists('.git')}}", method: "shell.run", params: { message: "git pull --ff-only" } },
  { method: "script.start", params: { uri: "install.js" } }
]}
