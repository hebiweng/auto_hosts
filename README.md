# auto_hosts

一个本地 Web 工具，用来从多组 DNS 服务器解析域名，汇总 A / AAAA 记录，并生成 Hosts 条目。

## 核心功能

- 按 DNS 服务器逐个解析域名，而不是只取第一个可用 DNS 的结果。
- 同时解析 IPv4 `A` 和 IPv6 `AAAA` 记录。
- 汇总并去重所有 DNS 返回的地址，不再用本机端口连通性过滤结果。
- 内置 Cloudflare、Google、AliDNS、DNSPod 的 DoH 兜底解析，减少本机 UDP 53 被拦截导致的漏结果。
- 生成可复制的 Hosts 内容。
- 可选保存到本地文件。
- 可选写入本机系统 Hosts。
- 可选通过 SSH 同步到服务器或 NAS 的 `/etc/hosts`。
- 可选通过 Bark 或邮件发送完成通知。
- 可检测本机 Hosts 中已经失效的 IP，并支持删除。

## 项目结构

```text
auto_hosts/
  app.py             # Flask 应用创建和启动
  config.py          # 默认配置和 DNS 分组
  dns_checker.py     # DNS A/AAAA 解析与结果汇总
  hosts.py           # 本机 Hosts 读取、写入、失效清理
  notifications.py   # Bark 和邮件通知
  routes.py          # Web API 路由
  server_sync.py     # SSH 同步服务器 Hosts
  state.py           # 任务日志和运行状态
  tasks.py           # 主任务编排
templates/
  index.html
static/
  css/app.css
  js/app.js
run.py
requirements.txt
```

## 运行方式

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python run.py
```

Windows 用户可直接双击 `run.bat` 一键启动服务。

启动后打开：

```text
http://127.0.0.1:5678
```

如果要写入或删除本机 Hosts：

- Windows：以管理员身份运行终端。
- macOS/Linux：使用 `sudo python run.py`。

## Docker 部署

```bash
# 拉取镜像
docker pull xiaoguiwk/auto_hosts:latest

# 启动容器（仅 DNS 解析 + Web 界面）
docker run -d -p 5678:5678 --name auto_hosts xiaoguiwk/auto_hosts:latest

# 如需写入本机 Hosts，需要 --network host 和 root 权限
docker run -d --network host --user root --name auto_hosts xiaoguiwk/auto_hosts:latest

# 或者自己构建
docker build -t auto_hosts . --no-cache
docker run -d -p 5678:5678 --name auto_hosts auto_hosts
```

启动后访问 `http://127.0.0.1:5678`。

## 注意

DNS 解析、Bark、邮件和 SSH 同步都依赖当前网络环境。不同地区、运营商、代理/VPN 状态下，DNS 返回结果可能不同。

## 示例 Hosts 条目

以下为工具实际解析得到的 GitHub 和 TMDB 可用 IP，可直接复制粘贴到系统 Hosts 文件中：

```hosts
# GitHub
140.82.113.3    github.com
140.82.114.3    github.com

# TMDB
13.224.177.82   api.themoviedb.org
13.224.177.100  api.themoviedb.org
143.204.214.2   api.tmdb.org
143.204.214.10  api.tmdb.org

# 时间：2026-04-30 10:00
```

> 注意：IP 可能随时间变化，建议定期运行工具获取最新结果。
