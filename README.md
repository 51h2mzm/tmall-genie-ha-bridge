# 天猫精灵 × Home Assistant 桥 POC

目标：把 **IN糖3** 当作语音输入/输出终端，所有逻辑仍由树莓派上的 Home Assistant 处理。  
本地 HA 不开放任何公网入站端口；唯一公网入口是 Tailscale Funnel，只反代到 Pi 本机
`127.0.0.1:8080` 上的桥进程。

> 目前是**固定意图 POC**，不是 ESPHome 语音卫星：天猫精灵不能把原始语音流直接交给 HA。
> 用户先说调用词“家庭助手”，再说固定指令；HA 处理并返回文本，技能同步 TTS 播报。

## 当前状态（2026-12-25）

| 项目 | 状态 |
|---|---|
| 代码仓库 | <https://github.com/51h2mzm/tmall-genie-ha-bridge>（public） |
| 容器镜像 | `ghcr.io/51h2mzm/tmall-genie-ha-bridge:latest`（GitHub Actions 构建，可匿名拉取） |
| 公网入口 | <https://raspberrypi.tail4c407e.ts.net>（Tailscale Funnel） |
| 桥进程 | Pi 本机 `tmall-genie-bridge.service`，uvicorn 监听 `127.0.0.1:8080` |
| Pi Agent | `ha-genie-agent.service` 已启用，`CLOUD_WS_URL=ws://127.0.0.1:8080/agent` |
| 连通性 | `/health` → `agents: 1`；只读 smoke test 通过（welcome / query_env / query_plug1_power） |

> Claw Cloud Run 已于 2026-05-11 停止服务，不再使用 Claw。桥现在直接运行在 Pi 上，由
> Tailscale Funnel 提供 HTTPS 入口；GHCR 镜像仅保留给 VPS / 其他容器云方案备用。
> 天猫私域技能创建、真机语音验证和消息推送尚未完成（等天猫技能平台操作）。

## 架构

```text
天猫精灵 IN糖3
    │ 语音
    ▼
阿里技能云
    │ HTTPS
    ▼
Tailscale Funnel  https://raspberrypi.tail4c407e.ts.net
    │ 反代到 Pi 本机 127.0.0.1:8080
    ▼
tmall-genie-bridge.service（FastAPI，cloud/app.py）
    │ 本机 WebSocket /agent
    ▼
ha-genie-agent.service（Pi）
    │ http://127.0.0.1:8123
    ▼
Home Assistant script.genie_command

HA 主动播报（待消息推送能力审核后启用）：
HA rest_command → 桥 /notify → 阿里消息推送 → 天猫精灵
```

安全设计：

- 桥只监听 `127.0.0.1:8080`，不监听局域网/公网网卡；Pi 路由器不需要端口转发；
- 云端桥到 Pi Agent 有 `AGENT_SECRET`；技能 URL 路径里有 `SKILL_PATH_SECRET`；
- HA 主动调用 `/notify` 用独立的 `NOTIFY_SECRET`；
- HA 使用长期访问令牌；令牌只在 Pi 的 `agent.env` 中；
- 只有 Tailscale Funnel 把 HTTPS 443 转入本机桥端口，HA 的 8123 不暴露。

## 目录

- `cloud/`：FastAPI 桥（天猫技能协议、出站 Agent、推送）
- `agent/`：树莓派上的 WebSocket Agent
- `deploy/tmall-genie-bridge.service`：Pi 本机桥的 systemd 单元
- `ha/genie_command.yaml`：HA 的固定意图脚本
- `ha/push_notify.yaml`：HA 主动 TTS 的 `rest_command` 模板（当前 HA 已预置）
- `docs/TMALL_PUSH.md`：消息推送能力/模板/凭据操作清单
- `docs/SKILL_INTENTS.md`：意图/示例语料/真机测试句子
- `docs/ARCHITECTURE.md`：当前消息交互时序图与网络拓扑图（Mermaid）
- `.github/workflows/docker.yml`：构建并推送 GHCR 镜像（可选）

## 1. Home Assistant 侧

把 `ha/genie_command.yaml` 的内容合并到 `/home/pi/homeassistant/scripts.yaml`，检查配置并重启 HA：

```bash
sudo docker exec homeassistant hass --script check_config -c /config
sudo docker restart homeassistant
```

当前脚本支持的意图名：

| 意图名 | 例子 | 结果 |
|---|---|---|
| `welcome` | 你好 | 欢迎语 |
| `query_env` | 查询温湿度 | 客厅/主卧温湿度 |
| `query_plug1_power` | 插座1功率 | 插座1功率/温度 |
| `turn_on_plug1` | 打开插座1 | 控制插座1 |
| `turn_off_plug1` | 关闭插座1 | 控制插座1 |
| `turn_on_plug3` | 打开客厅插座 | 控制插座3（客厅） |
| `turn_off_plug3` | 关闭客厅插座 | 控制插座3（客厅） |
| `query_plug3_power` | 查询客厅插座功率 | 插座3功率/温度 |
| `turn_on_lamp` | 打开台灯 | 控制卧室台灯 |
| `turn_off_lamp` | 关闭台灯 | 控制卧室台灯 |
| `test` | 测试通知 | 发送 HA 通知 |
| 其他/`fallback` | 随便 | “只支持固定指令” |

脚本通过 `stop` 的 `response_variable` 返回 `{"speech": "..."}`。桥只负责传输，真正逻辑在 HA。

## 2. 容器镜像（可选）

`.github/workflows/docker.yml` 在 push 到 `main` 时自动构建并推送：

```text
ghcr.io/51h2mzm/tmall-genie-ha-bridge:latest
```

当前 Funnel 部署直接从源码用 venv 运行，不依赖该镜像。如果以后改用 VPS、腾讯云
CloudBase 云托管或其他容器云，可以直接用这个镜像，再把 Agent 的 `CLOUD_WS_URL` 改成
`wss://<bridge-domain>/agent`。

## 3. 在 Pi 上部署桥（当前方案：uvicorn + Tailscale Funnel）

### 3.1 安装依赖并启动 systemd 服务

```bash
cd /home/pi/tmall-genie-ha-bridge
python3 -m venv .venv
.venv/bin/pip install -r cloud/requirements.txt

# 首次部署：从模板创建 .env 并填入随机长字符串；已有 .env 时不要覆盖
cp cloud.env.example .env
chmod 600 .env
# 编辑 .env：AGENT_SECRET / SKILL_PATH_SECRET / NOTIFY_SECRET

sudo cp deploy/tmall-genie-bridge.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now tmall-genie-bridge
systemctl status tmall-genie-bridge --no-pager
curl -s http://127.0.0.1:8080/health
```

`.env` 已被 `.gitignore` 忽略，`chmod 600`；不要提交或外传其中的值。

### 3.2 用 Tailscale Funnel 提供 HTTPS 入口

```bash
sudo tailscale funnel --bg --yes 8080
sudo tailscale funnel status
```

首次启用 Funnel 时，Tailscale 会要求先给 tailnet 启用 HTTPS 证书并授权 Funnel：
命令会打印形如 `https://login.tailscale.com/f/funnel?node=...` 的确认链接，打开确认即可。
之后 Funnel 把 `https://raspberrypi.tail4c407e.ts.net` 反代到 `http://127.0.0.1:8080`。

验证：

```bash
curl -s https://raspberrypi.tail4c407e.ts.net/health
# {"status":"ok","agents":1,"pending":0,"skill_path_secret":true,...,"push_configured":false}
```

### 3.3 快速 smoke test（只读意图）

```bash
cd /home/pi/tmall-genie-ha-bridge
.venv/bin/python scripts/smoke_test.py \
  --base https://raspberrypi.tail4c407e.ts.net \
  --secret "$(grep '^SKILL_PATH_SECRET=' .env | cut -d= -f2-)"
```

注意：

- 桥只监听 `127.0.0.1:8080`；不要对公网开放 HA 的 8123 或 SSH 的 22；
- Funnel 有不可配置的带宽限制，只适合当前这种低频固定意图流量；高吞吐场景请换 VPS / 容器云；
- `scripts/smoke_test.py` 默认只用 `welcome` / `query_env` / `query_plug1_power` 三个只读意图，
  不要在未确认安全时传控制类的 `--intent turn_on_plug1` 等。

### 3.4 部署到其他云端时的环境变量

如果以后改到别的主机（VPS / CloudBase 等），同样运行 `cloud/` 里的 FastAPI 应用，配置：

```text
AGENT_SECRET=<随机长字符串>
SKILL_PATH_SECRET=<随机长字符串>
NOTIFY_SECRET=<随机长字符串>          # 只有推送时必填
SKILL_TIMEOUT=1.6                   # 可选
LOG_LEVEL=INFO
# 可选；用路径 secret 时不需要
# TMALL_TOKEN=<技能平台的鉴权 token>
```

## 4. 树莓派 Agent

当前桥和 Agent 在同一台 Pi 上，`/home/pi/ha-genie-agent/agent.env` 里：

```text
CLOUD_WS_URL=ws://127.0.0.1:8080/agent
```

如果以后桥迁移到外部云端，把 `CLOUD_WS_URL` 改成 `wss://<bridge-domain>/agent` 即可。

Agent 目录已在 `/home/pi/ha-genie-agent/`，包含 `.venv`、`agent.py`、`agent.env`（含 HA 长期令牌）。
从仓库重新安装时：

```bash
cd /home/pi/ha-genie-agent
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp agent.env.example agent.env   # 已有 agent.env 时不要覆盖
chmod 600 agent.env
# 编辑 agent.env：CLOUD_WS_URL、AGENT_SECRET（与桥一致）、HA_URL、HA_TOKEN、HA_SCRIPT
```

systemd 单元 `/etc/systemd/system/ha-genie-agent.service`（仓库里有副本 `agent/ha-genie-agent.service`）：

```ini
[Unit]
Description=Tmall Genie Home Assistant bridge agent
After=network-online.target docker.service
Wants=network-online.target

[Service]
Type=simple
User=pi
WorkingDirectory=/home/pi/ha-genie-agent
EnvironmentFile=/home/pi/ha-genie-agent/agent.env
ExecStart=/home/pi/ha-genie-agent/.venv/bin/python /home/pi/ha-genie-agent/agent.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

启动并检查：

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now ha-genie-agent
systemctl status ha-genie-agent --no-pager
sudo journalctl -u ha-genie-agent -n 20 --no-pager
curl -s http://127.0.0.1:8080/health     # agents 应为 1
```

HA 长效令牌在 HA 页面右上角头像 → 用户 → 安全 → 长期访问令牌里创建，名称可以写
`tmall-genie-bridge`。不要把这个令牌发到群里或提交到 Git。

## 5. 天猫精灵私域技能

在 <https://iap.aligenie.com/> 创建「私域技能」：

1. 调用词：**家庭助手**；
2. 语音交互模型里创建意图。注意平台例句**只接受中英文和空格**（数字/标点会被拒绝），
   所以“插座1”要写成“插座一”等；完整清单见 `docs/SKILL_INTENTS.md`：
   - `welcome`：示例语料“你好”
   - `query_env`：“查询温湿度”“客厅和主卧温度多少”
   - `query_plug1_power`：“插座功率”“插座现在多少瓦”
   - `turn_on_plug1`：“打开插座一”
   - `turn_off_plug1`：“关闭插座一”
   - `test`：“测试通知”
   - `fallback`：“随便”；把默认意图设为它

   保存意图后，在任一意图编辑页点右上角 **语音交互模型训练**（异步生效），再到“测试 → 在线测试”
   输入 `家庭助手查询温湿度` 验证；成功后测试页会显示意图 `query_env` 和播报文本。
   2026-12-25 当前已创建并验证 `welcome` / `query_env` / `query_plug1_power` / `turn_on_plug1`；
   其余按用户要求暂缓。验证文件已放在 `cloud/static/aligenie/`。
3. 服务部署选择自建服务，服务地址填：

```text
https://raspberrypi.tail4c407e.ts.net/skill/<SKILL_PATH_SECRET>
```

4. 平台会要求下载一个认证文件（通常路径形如 `/aligenie/<hash>.txt`）。把文件放到 Pi 上：

```text
/home/pi/tmall-genie-ha-bridge/cloud/static/aligenie/<hash>.txt
```

   放好后直接用浏览器/平台验证；如果改了代码或配置，在 Pi 上执行：

```bash
cd /home/pi/tmall-genie-ha-bridge
git pull --ff-only
sudo systemctl restart tmall-genie-bridge
```

5. 在“真机测试”里把 IN糖3 加为测试设备，然后说：

```text
天猫精灵，家庭助手，查询温湿度
```

如果平台页面有“鉴权 token”字段，可以先留空；路径 secret 已经承担访问控制。若平台强制要求
token，设置一个随机值，并在桥的 `.env` 里加 `TMALL_TOKEN=<同一个值>` 后重启
`tmall-genie-bridge`，桥会校验请求里的 `token`。

## 6. HA 主动播报（需要消息推送能力）

需要先在天猫技能平台申请 **消息推送_定制机版**（“普通版”只适用于带屏自定义语音技能和安卓 APP，
IN糖3 用不了），并创建、审核通过一个语音播报模板（占位符默认 `content`）。之后在
`/home/pi/tmall-genie-ha-bridge/.env` 追加 `GENIE_PUSH_*` 配置（见 `docs/TMALL_PUSH.md`），
重启 `tmall-genie-bridge`。`/health` 应返回 `push_configured: true`。

HA 侧已预置 `rest_command.tmall_genie_speak` 和 `script.genie_speak`（URL / Bearer 在
`secrets.yaml` 的 `tmall_notify_url` / `tmall_notify_auth` 中）。典型用法：

```yaml
service: script.genie_speak
data:
  message: "客厅温度过高，请检查。"
```

HA 调用桥的 `/notify`，桥再用阿里消息推送让 IN糖3 说话。HA 不需要开放任何入站端口。

## 常见问题

- **平台说服务不可达**：在 Pi 上检查 `systemctl is-active tmall-genie-bridge`、
  `sudo tailscale funnel status`、`curl -s http://127.0.0.1:8080/health`；再看
  `sudo journalctl -u tmall-genie-bridge -n 50 --no-pager`。
- **`/health` 显示 agents: 0**：检查 `/home/pi/ha-genie-agent/agent.env` 的 `CLOUD_WS_URL`
  和 `AGENT_SECRET`，查看 `sudo journalctl -u ha-genie-agent -f`。
- **技能有回复但内容不对**：查看桥日志 `sudo journalctl -u tmall-genie-bridge -f` 里的
  `skill intent=...`，确认意图名与上面的表一致。
- **没有语音回复**：检查 HA 脚本是否返回 `speech`（`/health` 的 `agents` 是否为 1，以及
  `sudo docker logs homeassistant --tail 50`）。
- **推送失败**：确认模板已审核、`IsDebug` 设置和 `deviceOpenId` 已从桥日志里拿到；见
  `docs/TMALL_PUSH.md`。
- **IN糖3 同时连着 Pi 蓝牙**：实测连着 Pi 的蓝牙 A2DP 时，平台请求/HA 都正常但用户听不到
  TTS 播报；在 Pi 上 `bluetoothctl power off` 断开蓝牙后 TTS 正常。恢复蓝牙（`power on`）
  后 A/B 复测仍无播报——蓝牙音乐与语音 TTS 在 IN糖3 上不能同时用，要用语音助手时先断开
  Pi 蓝牙，或改用其他音乐输出方式。

## 安全说明

- 不要把 `AGENT_SECRET`、`SKILL_PATH_SECRET`、`NOTIFY_SECRET`、`HA_TOKEN`、`GENIE_PUSH_*`
  提交到 Git；`.env`、`agent.env` 已在 `.gitignore` 中（`HANDOFF.md` 也排除）。
- 本地 HA 不暴露公网；只有 Tailscale Funnel 的 HTTPS 入口暴露到桥，且 Funnel 仅指向
  127.0.0.1:8080。
- 天猫精灵语音识别仍发生在阿里云；自定义技能不是本地语音识别。
- 当前是固定意图 POC；后续可加 `anyText` 意图并接 HA Assist/LLM，但会增加延迟和复杂度。
