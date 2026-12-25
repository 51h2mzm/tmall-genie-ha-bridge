# 当前消息交互逻辑与网络拓扑

可直接打开渲染版 **[architecture.html](diagrams/architecture.html)**（两张 PNG 已内嵌，可离线查看）；
也可以单独打开 [message-flow.png](diagrams/message-flow.png) 或 [network-topology.png](diagrams/network-topology.png)。
下文保留 Mermaid 源。

> 状态快照：2026-12-25 22:45 CST。`tmall-genie-bridge`、`ha-genie-agent`、`tailscaled` 均为 active，
> `/health` 返回 `agents=1`；`push_configured=false`；Pi 蓝牙 `Powered:no`；
> 插座1 ON、插座3 ON、台灯 OFF。

## 1. 语音控制消息流

```mermaid
sequenceDiagram
    autonumber
    actor U as 用户
    participant G as 天猫精灵 IN糖3
    participant A as 阿里云 · 天猫精灵 NLU / 技能平台
    participant F as Tailscale Funnel
    participant B as Pi · tmall-genie-bridge
    participant AG as Pi · ha-genie-agent
    participant H as Home Assistant
    participant D as 受控设备

    U->>G: “天猫精灵，家庭助手，关闭客厅插座”
    Note over U,G: 第一轮要带唤醒词 + 调用词「家庭助手」
    G->>A: 语音（Wi-Fi）→ ASR / NLU
    A->>A: 命中 intentName=turn_off_plug3<br/>带 utterance、sessionId、deviceOpenId
    A->>F: HTTPS POST /skill/&lt;SKILL_PATH_SECRET&gt;
    F->>B: Funnel 反代 → 127.0.0.1:8080
    B->>B: 校验路径密钥 · 记下 deviceOpenId
    B->>AG: 本机 WebSocket /agent<br/>{type:"command", request_id, intent, text}
    AG->>H: POST /api/services/script/genie_command?return_response<br/>{"intent":"turn_off_plug3","text":...}
    H->>H: genie_command 的 choose 分支匹配 intent
    H->>D: switch.turn_off（entity_id=插座3的开关）
    D-->>H: 状态 ON → OFF
    H-->>AG: service_response.speech=“已关闭客厅的插座3。”
    AG-->>B: WebSocket {type:"response", request_id, speech}
    B-->>A: HTTP 200 {returnCode:"0", returnValue:{reply, resultType:"RESULT"}}
    A->>G: 云端 TTS 合成（由天猫精灵音箱播报）
    G-->>U: “已关闭客厅的插座3。”
```

关键点：

- 第一轮必须说完整的“天猫精灵，**家庭助手**，……”；漏掉调用词时天猫精灵会走原生智能家居，
  出现“您还没有绑定设备”的兜底回复（实测），请求不会到桥。
- 例句只在阿里云侧决定“哪句话 → 哪个 intentName”；intentName 再由 HA 的
  `scripts.yaml` → `script.genie_command` 的 `choose` 分支映射到具体实体。
- 新加或修改例句后要在控制台点一次「语音交互模型训练」；没有训练或没有「单轮对话表达」时，
  在线测试会显示 `意图/null`。
- TTS 是阿里云生成的，需要天猫精灵在线。IN糖3 通过 Pi 的蓝牙 A2DP 放音乐时，
  实测管家 TTS 听不到；本文快照时 Pi 蓝牙已关闭。
- 「在线测试」走同一条 `/skill/...` → 桥 → Agent → HA 链路，区别是平台不带真机
  `deviceOpenId`。

## 2. HA 主动播报（已预置，当前未生效）

```mermaid
sequenceDiagram
    participant H as Home Assistant
    participant R as rest_command.tmall_genie_speak
    participant B as bridge /notify
    participant P as push.py
    participant A as openapi.aligenie.com
    participant G as 天猫精灵 IN糖3

    H->>R: script.genie_speak(message=...)
    R->>B: HTTPS POST /notify（Bearer NOTIFY_SECRET）
    B->>B: 校验 NOTIFY_SECRET、push.configured()
    alt 当前状态：未配置 GENIE_PUSH_*
        B-->>H: 503 push is not configured
    else 已申请“消息推送_定制机版”并配置好凭据
        B->>P: push_text(text)
        P->>A: 消息推送 API（模板 content、deviceOpenId）
        A->>G: 播报
        B-->>H: 200 {"ok": true}
    end
```

当前 `/health` 显示 `push_configured=false`，所以 HA 调 `script.genie_speak` 会收到 503。
`GENIE_PUSH_TARGET_ID` 已是 IN糖3 的真实 `deviceOpenId`，尚缺的是推送凭据。

## 3. 网络拓扑

```mermaid
flowchart TB
    subgraph NET["公网 / Internet"]
        ALI["阿里云 · 天猫精灵<br/>ASR / NLU / TTS · 技能平台<br/>iap.aligenie.com · 技能 ID 123801"]
        TS["Tailscale Funnel<br/>raspberrypi.tail4c407e.ts.net<br/>公网仅 443 → Pi 127.0.0.1:8080"]
        PUSH["openapi.aligenie.com<br/>消息推送 API<br/>（待开通）"]
        GH["GitHub / Actions / GHCR<br/>51h2mzm/tmall-genie-ha-bridge<br/>部署面，不在运行数据面"]
    end

    subgraph LAN["家庭局域网 192.168.31.0/24 · 网关 192.168.31.1"]
        IN["天猫精灵 IN糖3<br/>Wi-Fi 在线 · 真机测试设备<br/>蓝牙 A2DP：当前关闭"]
        subgraph PI["树莓派 raspberrypi · 192.168.31.209 · Tailscale 100.88.61.40"]
            BR["tmall-genie-bridge.service<br/>uvicorn 127.0.0.1:8080<br/>/skill/&lt;secret&gt; · /agent · /notify<br/>/health · /aligenie/*.txt"]
            AG["ha-genie-agent.service<br/>CLOUD_WS_URL=ws://127.0.0.1:8080/agent"]
            HA["Home Assistant 容器<br/>127.0.0.1:8123<br/>script.genie_command"]
            BT["Pi 蓝牙适配器<br/>A2DP 音乐 → IN糖3<br/>当前 Powered:no"]
        end
        D1["插座1 · 主卧<br/>switch.cuco_cn_2027044216_v3_on_p_2_1<br/>ON"]
        D2["插座3 · 客厅<br/>米家智能插座3<br/>switch.cuco_cn_848350796_v3_on_p_2_1<br/>ON"]
        D3["台灯 · 北卧2<br/>欧普智能护眼台灯 Pro<br/>light.wo_shi_ou_pu_..._pro<br/>OFF"]
        PC["Windows 管理机 192.168.31.131<br/>Chrome → iap.aligenie.com<br/>SSH 22 → Pi（LAN / Tailscale）"]
    end

    IN -- 语音 Wi-Fi --> ALI
    ALI -- 云端 TTS（蓝牙连着 Pi 时听不到）--> IN
    ALI -- "HTTPS POST /skill/SKILL_PATH_SECRET" --> TS
    TS -- "Funnel → 127.0.0.1:8080" --> BR
    BR -- "本机 WebSocket /agent" --> AG
    AG -- "HTTP 127.0.0.1:8123 /api/services/script/genie_command" --> HA
    HA -- "xiaomi_home 集成" --> D1
    HA --> D2
    HA --> D3
    HA -.->|"rest_command /notify（已预置，当前 503）"| TS
    IN -.->|"蓝牙 A2DP 音乐（当前断开）"| BT
    PUSH -.->|"待配置 GENIE_PUSH_*"| BR
    GH -.->|"git push / 构建镜像"| PI
    PC -.->|"管理 / 配意图"| ALI
```

## 4. 入口与端口

| 组件 | 位置 | 入口/说明 |
|---|---|---|
| Tailscale Funnel | Pi `tailscaled` | 公网唯一入口 `https://raspberrypi.tail4c407e.ts.net` → `127.0.0.1:8080` |
| 技能回调 | bridge | `POST /skill/<SKILL_PATH_SECRET>`（`skill_path_secret=true`，`tmall_token=false`） |
| Agent WS | bridge | `ws://127.0.0.1:8080/agent`，Agent 主动连出；仅本机 |
| Home Assistant | Pi Docker | `http://127.0.0.1:8123`；只给本机/家庭局域网 |
| 主动播报 | bridge | `POST /notify`，Bearer `NOTIFY_SECRET`；当前 `push_configured=false` → 503 |
| 健康检查 | bridge | `GET /health` |
| 平台域名验证 | bridge | `GET /aligenie/20c49e8eff7126c35d47388281e4f5c9.txt` |
| 路由器端口转发 | 192.168.31.1 | **无**（只靠 Tailscale Funnel 出站隧道） |

## 5. 当前 10 个意图与实体

| 意图标识 | 作用 |
|---|---|
| `welcome` | 欢迎语 |
| `query_env` | 客厅/主卧温湿度 |
| `query_plug1_power` | 插座1 功率/温度 |
| `turn_on_plug1` / `turn_off_plug1` | 插座1（主卧）开/关 |
| `query_plug3_power` | 插座3（客厅）功率/温度 |
| `turn_on_plug3` / `turn_off_plug3` | 插座3（客厅）开/关 |
| `turn_on_lamp` / `turn_off_lamp` | 台灯（北卧2）开/关 |

未创建：`test`、`fallback` 和默认意图。
