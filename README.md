# 天猫精灵 × Home Assistant 云桥 POC

目标：把 **IN糖3** 当作语音输入/输出终端，所有逻辑仍由树莓派上的 Home Assistant 处理。  
本地 HA 不开放任何公网入站端口；只由树莓派主动连接云端桥。

```text
天猫精灵 IN糖3
    │ 语音
    ▼
阿里技能云
    │ HTTPS
    ▼
Claw Cloud Run 云端桥（唯一公网入口）
    │
    │ Pi 主动出站 WebSocket
    ▼
Pi 上的 ha-genie-agent
    │ localhost
    ▼
Home Assistant（script.genie_command）

HA 主动播报：
HA rest_command → 云端桥 /notify → 阿里消息推送 → 天猫精灵
```

> 目前是**固定意图 POC**，不是 ESPHome 语音卫星：天猫精灵不能把原始语音流直接交给 HA。  
> 用户先说调用词“家庭助手”，再说固定指令；HA 处理并返回文本，技能同步 TTS 播报。

## 目录

- `cloud/`：FastAPI 云端桥（天猫技能协议、出站 Agent、推送）
- `agent/`：树莓派上的 WebSocket Agent
- `ha/genie_command.yaml`：HA 的固定意图脚本
- `ha/push_notify.yaml`：完成后用于 HA 主动 TTS 的 `rest_command`/脚本示例
- `docs/TMALL_PUSH.md`：消息推送能力/模板/凭据操作清单
- `docs/SKILL_INTENTS.md`：意图/示例语料/真机测试句子
- `.github/workflows/docker.yml`：构建并推送 GHCR 镜像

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
| `query_env` | 查询温湿度 | 客厅/卧室温湿度 |
| `query_plug1_power` | 插座1功率 | 插座1功率/温度 |
| `turn_on_plug1` | 打开插座1 | 控制插座1 |
| `turn_off_plug1` | 关闭插座1 | 控制插座1 |
| `test` | 测试通知 | 发送 HA 通知 |
| 其他/`fallback` | 随便 | “只支持固定指令” |

脚本通过 `stop` 的 `response_variable` 返回 `{"speech": "..."}`。云端桥只负责传输，真正逻辑在 HA。

## 2. 构建云端镜像

1. 在 GitHub 新建 public 仓库，例如 `tmall-genie-ha-bridge`；
2. 把本目录推上去：

```bash
git init
git add .
git commit -m "init"
git branch -M main
git remote add origin https://github.com/<你的用户名>/tmall-genie-ha-bridge.git
git push -u origin main
```

3. 等 GitHub Actions 完成，镜像地址为：

```text
ghcr.io/<你的用户名>/tmall-genie-ha-bridge:latest
```

如果仓库是 private，需要在仓库 → Packages 里把该 package 设为 public（Claw 拉取镜像需要）。

## 3. 部署 Claw Cloud Run

用 GitHub 账号登录 `claw.cloud`，App Launchpad → Create App：

- Image：`ghcr.io/<你的用户名>/tmall-genie-ha-bridge:latest`
- Region：Japan 或 Singapore（Claw 默认给公网 HTTPS）
- 规格：0.1 CPU / 256MB
- Port：`8080`，开启 Public Access
- 得到形如 `https://xxxx.claw.cloud` 的地址

环境变量：

```text
AGENT_SECRET=<随机长字符串>
SKILL_PATH_SECRET=<随机长字符串>
NOTIFY_SECRET=<随机长字符串>          # 只有推送时必填
SKILL_TIMEOUT=1.6                   # 可选
LOG_LEVEL=INFO
# 可选；用路径 secret 时不需要
# TMALL_TOKEN=<技能平台的鉴权 token>
```

生成随机值可用：

```bash
openssl rand -hex 24
```

先检查服务：

```bash
curl https://<claw-domain>/health
# {"status":"ok","agents":0,...}
```

云端桥部署、但还没上天猫平台时，可以用仓库里的 `scripts/smoke_test.py` 模拟技能请求（只读意图）：

```bash
python3 scripts/smoke_test.py \
  --base https://<claw-domain> \
  --secret <SKILL_PATH_SECRET>
```

### 可选：消息推送

需要先在技能平台申请「消息推送」能力，并创建、审核通过一个语音播报模板。之后在 Claw 配：

```text
GENIE_PUSH_ACCESS_KEY=<应用 AccessKey>
GENIE_PUSH_ACCESS_SECRET=<应用 AccessSecret>
GENIE_PUSH_TEMPLATE_ID=<审核通过的模板 ID>
GENIE_PUSH_SKILL_ID=<技能 ID>
GENIE_PUSH_ORG_ID=<OrganizationId>
GENIE_PUSH_IS_DEBUG=true            # 私域/未发布期间通常 true
# 可选；不填则用最近一次技能请求里的 deviceOpenId
# GENIE_PUSH_TARGET_ID=<DEVICE_OPEN_ID 或 USER_OPEN_ID>
# GENIE_PUSH_TARGET_TYPE=DEVICE_OPEN_ID
```

## 4. 树莓派 Agent

在 Pi 上准备目录、虚拟环境和环境变量：

```bash
mkdir -p /home/pi/ha-genie-agent
# 在 Mac/工作区把 agent/ 目录传上去
scp -r agent/* pi@192.168.31.209:/home/pi/ha-genie-agent/
ssh pi@192.168.31.209
cd /home/pi/ha-genie-agent
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp agent.env.example agent.env
chmod 600 agent.env
nano agent.env
```

HA 长效令牌在 HA 页面右上角头像 → 用户 → 安全 → 长期访问令牌里创建，名称可以写 `tmall-genie-bridge`。不要把这个令牌发到群里或提交到 Git。

在 `agent.env` 中填写：

```text
CLOUD_WS_URL=wss://<claw-domain>/agent
AGENT_SECRET=<与云端 AGENT_SECRET 相同>
HA_URL=http://127.0.0.1:8123
HA_TOKEN=<HA 长效访问令牌>
HA_SCRIPT=genie_command
```

创建 systemd 服务 `/etc/systemd/system/ha-genie-agent.service`：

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

启动：

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now ha-genie-agent
sudo systemctl status ha-genie-agent
```

云端 `/health` 应显示 `agents: 1`。Agent 只连出，不需要路由器端口转发。

## 5. 天猫精灵私域技能

在 <https://iap.aligenie.com/> 创建「私域技能」：

1. 调用词：例如 **家庭助手**；
2. 语音交互模型里创建意图：
   - `welcome`：示例语料“你好”
   - `query_env`：“查询温湿度”“客厅和卧室温度多少”
   - `query_plug1_power`：“插座1功率”“插座1现在多少瓦”
   - `turn_on_plug1`：“打开插座1”
   - `turn_off_plug1`：“关闭插座1”
   - `test`：“测试通知”
   - `fallback`：“随便”；把默认意图设为它
3. 服务部署选择自建服务，服务地址填：

```text
https://<claw-domain>/skill/<SKILL_PATH_SECRET>
```

4. 平台会要求下载一个认证文件（通常路径形如 `/aligenie/<hash>.txt`）。把文件放到：

```text
cloud/static/aligenie/<hash>.txt
```

再 push 到 GitHub，等 Claw 自动更新后，回到平台点验证。

5. 在“真机测试”里把 IN糖3 加为测试设备，然后说：

```text
天猫精灵，家庭助手，查询温湿度
```

如果平台页面有“鉴权 token”字段，可以先留空；路径 secret 已经承担访问控制。若平台强制要求 token，设置一个随机值，并在 Claw 配 `TMALL_TOKEN`，云端会校验请求里的 `token`。

## 6. HA 主动播报（需要推送能力）

完成 Claw 推送环境变量后，把 `ha/push_notify.yaml` 合并到 HA 配置，并替换其中的域名和 `NOTIFY_SECRET`。典型用法：

```yaml
service: script.genie_speak
data:
  message: "客厅温度过高，请检查。"
```

HA 调用云端 `/notify`，云端再用阿里消息推送让 IN糖3 说话。HA 不需要开放任何入站端口。

## 常见问题

- **平台说服务不可达**：检查 Claw App 是否运行、端口是否为 8080、Public Access 是否开启。
- **`/health` 显示 agents: 0**：检查 Pi 的 `CLOUD_WS_URL`、`AGENT_SECRET`，查看 `journalctl -u ha-genie-agent -f`。
- **技能有回复但内容不对**：查看 Claw 日志里的 `skill intent=...`，确认意图名与上面的表一致。
- **没有语音回复**：检查 HA 脚本是否返回 `service_response.speech`，以及 Agent 是否能访问 HA。
- **推送失败**：确认模板已审核、`IsDebug` 设置和 `deviceOpenId` 已从技能请求日志中拿到。
- **IN糖3 同时连着 Pi 蓝牙**：云端 TTS 和蓝牙音乐可能互相抢占，需要真机测试；先确保 Wi-Fi/天猫账号在线。

## 安全说明

- 不要把 `AGENT_SECRET`、`SKILL_PATH_SECRET`、`NOTIFY_SECRET`、`HA_TOKEN`、`GENIE_PUSH_*` 提交到 Git。
- 本地 HA 不暴露公网；只有云端桥有公网入口。
- 天猫精灵语音识别仍发生在阿里云；自定义技能不是本地语音识别。
- 当前是固定意图 POC；后续可加 `anyText` 意图并接 HA Assist/LLM，但会增加延迟和复杂度。
