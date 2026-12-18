module.exports = {
  version: "8.0.0",
  title: "FLiTo",
  description: "Local image-to-3D research canvas powered by Apple's FLiTo. Generate, arrange and export 3D objects.",
  icon: "icon.png",
  menu: async (kernel, info) => {
    const installed = info.exists(".installed") && info.exists("node_modules/three/build/three.module.js") && info.exists("app/demos/flito/fastapi_flito_demo.py")
    for (const [script, label] of [["install.js","Installing"],["update.js","Updating"],["reset.js","Resetting"]]) {
      if (info.running(script)) return [{ default: true, icon: "fa-solid fa-terminal", text: label, href: script }]
    }
    if (info.running("start.js")) {
      const local = info.local("start.js")
      return local?.url ? [
        { default: true, icon: "fa-solid fa-cube", text: "Open FLiTo", href: local.url },
        { icon: "fa-solid fa-terminal", text: "Terminal / Stop", href: "start.js" },
      ] : [{ default: true, icon: "fa-solid fa-terminal", text: "Starting", href: "start.js" }]
    }
    const menu = installed ? [
      { default: true, icon: "fa-solid fa-play", text: "Start", href: "start.js" },
      { icon: "fa-solid fa-rotate", text: "Update", href: "update.js" },
      { icon: "fa-solid fa-plug", text: "Reinstall", href: "install.js" },
    ] : [{ default: true, icon: "fa-solid fa-download", text: "Install", href: "install.js" }]
    if (info.exists("app") || installed) menu.push({ icon: "fa-solid fa-broom", text: "Reset runtime (keep projects)", href: "reset.js" })
    menu.push({ icon: "fa-solid fa-book", text: "Instructions & license", href: "README.md?raw=true" })
    return menu
  }
}
