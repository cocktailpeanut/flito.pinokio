"""Smoke test: start tests/mock_server.py, then run this with Python Playwright."""
from playwright.sync_api import sync_playwright
from PIL import Image
import tempfile, pathlib, json, time, os
with tempfile.TemporaryDirectory() as d, sync_playwright() as p:
    path=pathlib.Path(d)/"chair.png";Image.new("RGB",(96,96),(210,128,60)).save(path)
    browser=p.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE"),headless=True,args=["--no-sandbox","--enable-webgl","--use-gl=angle","--use-angle=swiftshader","--enable-unsafe-swiftshader","--disable-dev-shm-usage"])
    page=browser.new_page(viewport={"width":1280,"height":800},accept_downloads=True)
    errors=[];page.on("pageerror",lambda err:errors.append(str(err)))
    page.on("console",lambda m:print("BROWSER",m.type,m.text[:300]) if m.type=="error" else None)
    page.on("response",lambda r:print("HTTP",r.status,r.url) if r.status>=400 else None)
    page.goto("http://127.0.0.1:8091/studio/",wait_until="domcontentloaded")
    page.locator("#connection.ready").wait_for(timeout=30000)
    page.screenshot(path="tests/empty.png")
    page.locator("#imageInput").set_input_files([str(path),str(path)])
    page.wait_for_function("document.querySelector('#objectCount').textContent === '2'",timeout=45000)
    assert page.locator("#objects .object").count()==2
    page.wait_for_timeout(1000); page.screenshot(path="tests/before-mesh.png")
    page.locator("#objectName").fill("Second object");page.locator("#objectName").press("Enter");page.locator("#px").fill("2.4");page.locator("#px").press("Enter")
    saved=page.evaluate("JSON.parse(localStorage.getItem('flito-studio-scene-v1'))")
    assert saved["objects"][1]["name"]=="Second object" and abs(saved["objects"][1]["position"][0]-2.4)<.001,saved
    page.locator("#mesh").click();page.locator("#toggleMesh").wait_for(timeout=30000)
    assert page.locator("#mesh").inner_text()=="Download GLB"
    with page.expect_download() as dl:page.locator("#mesh").click()
    assert dl.value.suggested_filename.endswith(".glb")
    page.locator("#toggleMesh").click()
    page.wait_for_timeout(1200)
    page.screenshot(path="tests/two-objects.png")
    with page.expect_download(timeout=30000) as dl: page.locator("#exportScene").click()
    import struct
    binary=pathlib.Path(dl.value.path()).read_bytes()
    assert dl.value.suggested_filename=="flito-scene.glb" and binary[:4]==b"glTF"
    n=struct.unpack_from("<I",binary,12)[0]
    gltf=json.loads(binary[20:20+n])
    assert len(gltf["scenes"][0]["nodes"])==2
    assert any(x.get("name")=="Second object" for x in gltf["nodes"])
    with page.expect_download() as dl:page.locator("#saveScene").click()
    exported=json.loads(pathlib.Path(dl.value.path()).read_text());assert len(exported["objects"])==2
    page.wait_for_timeout(700)
    fresh=browser.new_page(viewport={"width":1280,"height":800});fresh.goto("http://127.0.0.1:8091/studio/");fresh.wait_for_function("document.querySelector('#objectCount').textContent==='2'",timeout=30000);fresh.close()
    page.reload();page.wait_for_function("document.querySelector('#objectCount').textContent==='2'",timeout=40000)
    page.locator("#objects .object").first.click();page.locator("#delete").click()
    assert page.locator("#objectCount").inner_text()=="1"
    page.on("dialog",lambda dialog:dialog.accept());page.locator("#clearScene").click();assert page.locator("#objectCount").inner_text()=="0"
    print("PASS: upload/generate twice, select/transform/rename, GLB decode/download, combined GLB, disk persistence, save, restore, delete, reset scene")
    assert not errors,errors
    browser.close()
