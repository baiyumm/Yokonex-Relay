from pathlib import Path
import os,sys,zipfile,hashlib,json
base=Path(__file__).resolve().parent
os.chdir(base)
if sys.version_info[:2]!=(3,10) or sys.platform!="win32" or sys.maxsize<2**32:
    raise SystemExit("Use Windows CPython 3.10 x64 with Tcl/Tk")
vendor=Path(sys.argv[1] if len(sys.argv)>1 else "vendor").resolve()
py=Path(sys.base_prefix)
out=base/"dist"
out.mkdir(exist_ok=True)
def files(folder):
    for p in sorted(folder.rglob("*")):
        parts=p.relative_to(folder).parts
        if not p.is_file() or set(parts)&{"test","tests","__pycache__","site-packages","idlelib","ensurepip","turtledemo"}:continue
        if p.suffix.lower() in (".pyc",".log",".pem",".key",".pfx",".bin",".tmp",".zip",".pdb",".lib"):continue
        if p.name in ("direct_url.json","segno.exe","sitecustomize.py","usercustomize.py"):continue
        yield p
def pack(name,items):
    dest=out/(name+".zip")
    with zipfile.ZipFile(dest,"w",zipfile.ZIP_DEFLATED,compresslevel=5) as z:
        for p,rel in items:
            z.write(p,name+"/"+Path(rel).as_posix())
    with zipfile.ZipFile(dest) as z:
        assert z.testzip() is None
    print(dest.name, dest.stat().st_size,hashlib.sha256(dest.read_bytes()).hexdigest())
from package_dodeca import make_download,make_loot_download
download=make_download(Path(sys.argv[2]) if len(sys.argv)>2 else base/"plugin"/"Yokonex.Dodeca"/"bin"/"Release",out)

def relay():
    yield download,download.name
    loot=make_loot_download(base/"plugin"/"YokonexLoot",out)
    yield loot,loot.name
    yield Path("README.md"),"README.md"
    for p in sorted(Path("relay").iterdir()):
        if p.is_file() and not p.name.startswith("test_") and p.suffix in (".py",".pyw",".mjs",".ico",".csv",".cmd"):
            yield p,p.name
    for folder in [".deps","mobile_lib","mobile_runtime","mobile_sdk"]:
        for p in files(vendor/folder):
            if folder=="mobile_runtime" and p.name not in ("node.exe","LICENSE","package.json"):continue
            yield p,p.relative_to(vendor)
    for n in ["python.exe","pythonw.exe","python310.dll","python3.dll","vcruntime140.dll","vcruntime140_1.dll","LICENSE.txt"]:
        yield py/n,Path("runtime")/n
    for folder in ("Lib","DLLs","tcl"):
        for p in files(py/folder):
            if folder=="Lib" and p.suffix not in (".py",".txt",".enc"):continue
            yield p,Path("runtime")/p.relative_to(py)
for n,v in (("mobile_runtime","22.22.0"),("mobile_sdk","3.6.7")):
    assert json.loads((vendor/n/"package.json").read_text("utf8"))["version"]==v
for n in (".deps/bleak/__init__.py","mobile_lib/segno/__init__.py","mobile_runtime/bin/node.exe","mobile_sdk/index.js"):
    assert (vendor/n).is_file()
pack("Yokonex-Relay-Local-2.20.2-test",relay())
pack("YokonexRelay",[(p,p.name) for p in sorted(Path("plugin/YokonexRelay").iterdir()) if p.suffix in (".csv",".ini",".png")])
pack("yokonex_isaac",[(Path("plugin/yokonex_isaac")/n,n) for n in ("main.lua","metadata.xml")])
