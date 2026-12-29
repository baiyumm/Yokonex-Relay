"""Build public preview from tracked files plus restored runtime directories."""
from pathlib import Path
import zipfile, subprocess
tracked=subprocess.check_output(['git','ls-files','-z']).decode().strip('\x00').split('\x00')
Path('dist').mkdir(exist_ok=True)
def pack(name,items):
    dest=Path('dist')/(name+'.zip')
    with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED) as z:
        for filename,arcname in items:
            p=Path(filename)
            assert p.is_file() and '..' not in p.parts and not p.is_absolute()
            assert p.suffix not in {'.pem','.key','.log','.pfx','.bin','.sha256'} and p.name not in {'hotspot.json','mobile-events.json','.env'}
            if p.name!='build_preview.py':
                data=p.read_bytes().lower()
                assert all(x not in data for x in (b'-----begin private key',b'github_pat_',b'c:\\users\\')),filename
            z.write(p,arcname)
    with zipfile.ZipFile(dest) as z:
        assert z.testzip() is None
        print(dest,len(z.namelist()),dest.stat().st_size)
root='Yokonex-Relay-Public-Preview/'
files=Path('runtime-files.txt').read_text(encoding='utf8').splitlines()
files.extend(n for n in tracked if '/' not in n and not n.startswith('.'))
pack('Yokonex-Relay-Public-2.6.3-preview.1',[(n,root+n) for n in files])
pack('Isaac-Public-Plugin-1.2.0',[(n,n[7:]) for n in tracked if n.startswith('plugin/')])
pack('Public-Static-Guide-preview.1',[(n,n) for n in tracked if n.startswith('deploy/')])
