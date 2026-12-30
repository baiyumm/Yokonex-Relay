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
    "defensive": "使用防御技能", "gem_break": "宝石战利品次数耗尽",
}
GUIDE = (
    "把 YokonexRelay 文件夹放到游戏 Mods 目录。游戏设置 → MODS 中启用并应用。"
    "中继水晶占一个战利品格，持有时全伤害 +20%。\n\n"
    "退出游戏后点击「启动游戏」，选择 RabbitSteel.exe。也可以在 Steam 启动选项填写下方参数。"
    "用普通方式启动不会生成联动日志。\n\n"
    "开启离线预览后进入单人战斗。当前只监听 1P。格挡和宝石耗尽为实验识别。"
    "日志可能含其他游戏信息，请勿分享。\n\n"
)

def default_log():
    return Path(os.environ["LOCALAPPDATA"])/"RabbitSteel"/"YokonexRelay.log"

GEMS = {b"it_"+name for name in (b"sapphire_violin",b"emerald_chestplate",
        b"amethyst_bracelet",b"topaz_charm",b"ruby_circlet")}
DEBUG = re.compile(rb"tset_debug\s+(\w+)\s+([\w.-]+)\s+time (\d{1,16})\r?")
DIRECT = {1:"battle_start",2:"hit",5:"primary",6:"secondary",7:"special",8:"defensive"}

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
                if (self.gem in GEMS and int(value)==0 and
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
