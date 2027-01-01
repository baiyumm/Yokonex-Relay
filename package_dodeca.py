"""Package only the selected mod version and its manifest. No local settings."""
import base64,json,zipfile
from pathlib import Path

def make_download(folder,out):
    config=folder/"ModConfig.json"
    meta=json.loads(config.read_text("utf8"))
    dll=meta["ModDll"]
    if meta["ModId"]!="Yokonex.Dodeca" or not dll.startswith("Yokonex.Dodeca.") or Path(dll).name!=dll or not dll.endswith(".dll"):
        raise ValueError("Unexpected Dodeca manifest")
    if meta["ModVersion"]!="0.30.2" or dll!="Yokonex.Dodeca.0302.dll":
        raise ValueError("Expected Dodeca 0.30.2 for this relay build")
    stage=folder
    for path in (stage/dll,stage/(dll[:-4]+".deps.json")):
        if not path.is_file():
            raise FileNotFoundError(path)
    archive=out/"Yokonex.Dodeca.zip"
    with zipfile.ZipFile(archive,"w",zipfile.ZIP_DEFLATED) as z:
        for path in [config,stage/dll,stage/(dll[:-4]+".deps.json")]:
            z.write(path,"Yokonex.Dodeca/"+path.name)
    return download_page(archive,"兔铁魔锁插件","魔锁插件","Reloaded-II 的 Mods 文件夹，再回到中继查看依赖安装步骤")

def make_loot_download(folder,out):
    archive=out/"YokonexLoot.zip"
    with zipfile.ZipFile(archive,"w",zipfile.ZIP_DEFLATED) as z:
        for name in ("Items.ini","Items.csv","Names.csv","Descriptions.csv","Items.png","Thumbnail.png","SheetList.csv"):
            z.write(folder/name,"YokonexLoot/"+name)
    return download_page(archive,"兔铁役次元战利品","役次元战利品","游戏的 Mods 文件夹，在游戏内启用 YokonexLoot")

def download_page(archive,title,label,where):
    data=base64.b64encode(archive.read_bytes()).decode("ascii")
    page=archive.with_suffix(".html")
    page.write_text("""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<title>"""+title+""" · Yokonex Relay</title>
<style>body{font:16px/1.8 system-ui;color:#20263a;background:#f2f0fa}
main{margin:12vh auto;padding:36px;max-width:480px;background:white;border-radius:20px}
a{display:inline-block;color:white;text-decoration:none;background:#6950b4;padding:9px 22px;border-radius:9px}</style>
<main>YOKONEX RELAY<h2>"""+title+"""</h2>
<p>如果下载没有自动开始，请点击下方按钮。</p>
<a id="save" download='""" + archive.name + """' href="data:application/zip;base64,"""+data+"""">下载"""+label+""" ZIP</a>
<p>解压到"""+where+"""。</p></main>
<script>document.getElementById('save').click()</script></html>""",encoding="utf8")
    return page
