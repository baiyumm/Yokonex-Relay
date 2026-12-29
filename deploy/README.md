# 以撒手机联动助手 · 部署交接

页面是纯静态中文单页，作者白宇猫猫。无数据库、无外部脚本、无账号登录，不负责控制设备。电脑端仍需设备中继中心与以撒游戏模组。不需要将电脑中继端口或游戏网关暴露到公网。

## 上线前

准备你控制的域名和一个 HTTPS 托管环境。建议单独使用 isaac 子域名。下文 isaac.example.com 是占位符，请换成实际域名。先选一种部署方式。

### 已有网站或静态托管

仅上传 public 目录里的 index.html，发布目录设为 public。不要上传整个压缩包。选择不会注入广告、统计脚本、登录页或重定向的服务。确认可以关闭或脱敏访问日志中的查询参数。站点使用 HTTPS，建议对照 Caddyfile 设置响应头。

### 独立 Linux 主机 + Docker Compose

适用条件为已安装 Docker 和 Compose，宿主机 80 和 443 端口未被其他服务占用。已有网站请用上一种方式，避免影响原站。
1. 将子域名的 A 记录指向服务器公网 IPv4，仅在 IPv6 可达时配置 AAAA。允许公网访问 TCP 80、443。
2. 将 deploy 目录放到服务器，进入该目录，复制 .env.example 为 .env。将其中的 SITE_HOST 改成实际主机名，不带协议、路径、端口或斜杠。
3. 检查后启动。首次会拉取 Caddy 镜像，并向证书机构申请 HTTPS 证书。
   
   docker compose config
   docker compose run --rm web caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile
   docker compose up -d
   docker compose ps

4. 停用可在同目录执行 docker compose down，保留证书卷。更新页面只需替换 public/index.html 后刷新。

## 连接码保护

役次元可能在初始网址上附加 connect_code 或 uid、token。页面启动后尝试清除地址栏参数，不使用、不保存、不转发这些凭证。但第一次请求已经到达服务器，清理地址栏不能清除服务端日志。提供的 Caddyfile 没有启用 HTTP 访问日志，仍须检查反向代理、CDN、错误日志和托管商策略。不能确认日志处理时，只把网站作为「游戏教程」，先留空「启动地址」。不要提供真实连接码给部署人员。

## 验收及 App 设置

1. 用手机流量浏览器访问 https://isaac.example.com/ ，检查证书、域名及三页切换。搜索 ghost 应只显示里雅各幽灵。试用复制 ID。
2. 仅用假参数访问 https://isaac.example.com/?connect_code=dummy-test 。确认加载后地址栏参数消失，检查托管系统不会保留该查询内容。不要用真实凭证测试。
3. 将静态网址仅填入「游戏教程」。请勿填入「启动地址」，以免 App 把连接凭据传给静态网站。
4. 页面本身不能替代 App 的扫码功能。看完说明请返回游戏详情页扫码。若跳转干扰扫码，可清空启动地址，只保留教程链接。

官方接入文档 https://github.com/YCY-YOKONEX/YCY-YOKONEX-OpenSource/blob/main/Instant%20Messaging/README.md
Caddy 自动 HTTPS https://caddyserver.com/docs/automatic-https

