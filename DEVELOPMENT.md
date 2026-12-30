# 维护与打包

使用 Windows x64 官方 CPython 3.10（本次为 3.10.6，包含 Tcl/Tk）。构建时请用干净的安装目录，build.py 会复制解释器、标准库和 Tcl/Tk。构建脚本仅接收开发者信任的依赖目录。

## 恢复依赖

从本仓库 local-v2.7.0 的中继中心 ZIP 提取 .deps、mobile_lib、mobile_runtime、mobile_sdk 四个目录到 vendor 下，保留上游许可证。也可以自行准备下列依赖。

- .deps 使用 pip install --target vendor/.deps bleak==3.1.0，Windows WinRT 组件版本为 3.2.1。
- mobile_lib 使用 pip install --target vendor/mobile_lib segno==1.6.6。
- mobile_runtime 是 npm 的 node-win-x64@22.22.0 包，目录内有 bin/node.exe。
- mobile_sdk 是 npm 的 @tencentcloud/chat@3.6.7 包，目录内有 index.js。

在仓库根目录执行 python -B build.py。也可以用 python -B build.py 路径 指向包含上述四个目录的文件夹。输出在 dist。普通用户直接下载发布包。

## 测试与发布

开发者可从根目录运行以下 PowerShell 命令。可选的网关集成测试还需要 GameHub 默认配置和用户波形，运行前设置 GAME_HUB_ROOT 指向安装目录。

~~~powershell
$env:PYTHONPATH = "$pwd\vendor\.deps"
python -B -m unittest discover -s relay
.\vendor\mobile_runtime\bin\node.exe relay\test_phone.mjs
~~~

本地版使用 main 和 local-vX.Y.Z。更新时先测试、检查 git diff 和暂存文件，提交源码后创建版本标签。将主程序、以撒插件、Rabbit and Steel 插件三个 ZIP 上传到对应 Release，并核对 SHA-256。不要提交运行环境、用户配置、证书、日志或 IM 凭据。公网开发线用独立分支和发布标签，不覆盖本地版。

本地版仅提供扫码和连接码登录，不启动手机网页服务。回归测试使用模拟消息和独立日志，不给设备发指令。

## 增加游戏

profiles.py 维护指令集和事件来源。内置以撒由 phone_events.Tail 读取日志，自定义游戏使用 LineTail 读取各自的专属日志。添加原生适配时扩展 Profile.events、tail、log、suggestion 及编辑器来源，并补充测试。读取器 poll(path) 返回 (事件键, 会话标识) 列表，tail.session 表示当前游戏会话。不得从指令集加载可执行脚本。

默认映射继续存放在 mobile-events.json，其他指令集的定义和绑定保存在 mobile-events.profiles.json。两者只保存在本机。切换时丢弃旧会话回调并重新建立日志游标，禁止沿用登录凭据或自动恢复发送。

## DDNet

基于 [DDNet 20.3](https://github.com/ddnet/ddnet/tree/20.3) 的客户端格式。ddnet_demo.py 保留上游频率表来源与许可，解析自动录像、地图传送层和快照差分。ddnet_events.py 按本机 PlayerInfo 过滤，使用 DDNetCharacter 的 FreezeEnd 判断冻结，周期按 50 tick/s 计算。HammerHit 只有坐标，目标归属为估计。ddnet_live.py 只读取用户主动创建的接收日志中的地图标识、死亡通知与快照，优先从本机地图缓存加载传送层，按快照基线重组并检查数据总和，不读取发送日志，不建立连接。接入方式仅在本次选择有效。

测试使用临时目录和合成快照。不要提交玩家录像、地图、网络记录或配置。
