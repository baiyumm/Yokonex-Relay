"""Rabbit and Steel 1P. Read only the tagged subset of GameMaker -output."""
import os
import re
import time
import uuid
from pathlib import Path

from phone_events import Tail

EVENTS = {
    "battle_start": "开始战斗", "hit": "受击", "block": "格挡", "death": "阵亡",
    "primary": "使用主技能", "secondary": "使用次技能", "special": "使用特殊技能",
    "defensive": "使用防御技能", "gem_break": "战利品次数耗尽", "enrage": "狂暴", "penalty": "惩罚",
}
def default_log():
    return Path(os.environ["LOCALAPPDATA"])/"RabbitSteel"/"YokonexRelay.log"

def valid_game(exe):
    return (exe.is_absolute() and exe.name.lower()=="rabbitsteel.exe"
            and exe.is_file() and (exe.parent/"Mods"/"YokonexRelay"/"SheetList.csv").is_file())


def valid_loader(exe):
    return exe.is_absolute() and exe.name.lower()=="reloaded-ii.exe" and exe.is_file()


def start_loader(exe):
    import subprocess
    env=os.environ.copy()
    runtime=exe.parent.parent/"runtime9"
    if (runtime/"dotnet.exe").is_file() and (runtime/"shared"/"Microsoft.WindowsDesktop.App").is_dir():
        env["DOTNET_ROOT"]=env["DOTNET_ROOT_X64"]=str(runtime)
        env["PATH"]=str(runtime)+os.pathsep+env.get("PATH","")
    subprocess.Popen([str(exe)],cwd=exe.parent,env=env)


def saved_game(config,validate=valid_game):
    try:
        exe=Path(config.read_text(encoding="utf8"))
        return exe if validate(exe) else None
    except (OSError,ValueError):
        return None


def save_game(config,exe):
    config.parent.mkdir(parents=True,exist_ok=True)
    temp=config.with_suffix(".tmp")
    temp.write_text(str(exe),encoding="utf8")
    temp.replace(config)


GEMS = {b"it_"+name for name in (b"sapphire_violin",b"emerald_chestplate",
        b"amethyst_bracelet",b"topaz_charm",b"ruby_circlet")}
DEBUG = re.compile(rb"tset_debug\s+(\w+)\s+([\w.-]+)\s+time (\d{1,16})\r?")
LIMITED_LOOT = GEMS | {b'it_phoenix_charm'}
DIRECT = {1:"battle_start",2:"hit",5:"primary",6:"secondary",7:"special",8:"defensive",13:"enrage",14:"penalty"}

class RabbitTail(Tail):
    def __init__(self):
        super().__init__()
        self.reset()

    def reset(self):
        self.epoch=self.session
        self.dead=False
        self.shield=None
        self.expect=None
        self.gem=None
        self.counts={}

    def decode(self,lines):
        if self.epoch!=self.session:self.reset()
        rows=[]
        def emit(key):rows.append((key,self.session))
        for line in lines:
            match=DEBUG.fullmatch(line)
            if not match:continue
            name,value,stamp=match.groups()
            if self.shield and int(stamp)-self.shield[0]>250:
                emit("block")
                self.shield=None
            if name.startswith(b"87352") and name==value and len(name)==7 and name.isdigit():
                n=int(name)-8735200
                self.expect=None
                if n==0:
                    self.session=str(uuid.uuid4())
                    self.reset()
                if n==1:
                    self.reset()
                if n==12:  # Octa restores HP immediately, even on consecutive lethal hits.
                    self.dead=False
                    self.shield=None
                    emit("death")
                if n==2:
                    self.shield=None
                if n==3:
                    self.shield=(int(stamp),time.monotonic())
                if n==2:self.expect="hp"
                if n==11:self.expect="gem"
                if n in DIRECT:emit(DIRECT[n])
            elif self.expect=="hp" and name==b"r_hp" and re.fullmatch(rb"-?\d+",value):
                self.expect=None
                if int(value)<=0 and not self.dead:emit("death")
                self.dead=int(value)<=0
            elif self.expect=="gem" and name==b"u_link":
                self.gem=value
                self.expect="count"
            elif self.expect=="count" and re.fullmatch(rb"ths[0-5]_sqVar0",name) and value.isdigit():
                self.expect=None
                slot=name[3]
                if (self.gem in LIMITED_LOOT and int(value)==0 and
                        self.counts.get(slot)==(self.gem,True)):
                    emit("gem_break")
                self.counts[slot]=(self.gem,int(value)>0)
            else:
                self.expect=None
        # A shield check also runs when a shield fails. Wait for same-frame damage.
        if self.shield is not None and time.monotonic()-self.shield[1]>=.25:
            self.shield=None
            emit("block")
        return rows
