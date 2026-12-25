from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
REG = r"C:\Windows\Fonts\msyh.ttc"
BOLD = r"C:\Windows\Fonts\msyhbd.ttc"


def F(size: int, bold: bool = False):
    return ImageFont.truetype(BOLD if bold else REG, size)


def lines_center(d, cx, cy, entries, gap=5):
    """entries: [(text, font, color)]; draw block centered at (cx, cy)."""
    items = []
    for text, font, color in entries:
        b = d.textbbox((0, 0), text, font=font)
        items.append((text, font, color, b))
    total = sum(b[3] - b[1] for _, _, _, b in items) + gap * (len(items) - 1)
    y = cy - total / 2
    for text, font, color, b in items:
        w = b[2] - b[0]
        h = b[3] - b[1]
        d.text((cx - w / 2 - b[0], y - b[1]), text, font=font, fill=color)
        y += h + gap
    return total


def lines_left(d, x, y, entries, gap=5):
    """entries: [(text, font, color)]; return next y."""
    for text, font, color in entries:
        b = d.textbbox((0, 0), text, font=font)
        d.text((x - b[0], y - b[1]), text, font=font, fill=color)
        y += (b[3] - b[1]) + gap
    return y


def rrect(d, rect, fill, outline, width=3, radius=18):
    d.rounded_rectangle(rect, radius=radius, fill=fill, outline=outline, width=width)


def arrow(d, points, color="#2563EB", width=4, head=13): 
    """Polyline arrow; arrow head at the last point."""
    d.line(points, fill=color, width=width, joint="curve")
    x1, y1 = points[-2]
    x2, y2 = points[-1]
    import math
    ang = math.atan2(y2 - y1, x2 - x1)
    left = (x2 - head * math.cos(ang - 0.42), y2 - head * math.sin(ang - 0.42))
    right = (x2 - head * math.cos(ang + 0.42), y2 - head * math.sin(ang + 0.42))
    d.polygon([(x2, y2), left, right], fill=color)


def label(d, cx, bottom, lines, color="#0F172A", size=15):
    """Draw a white label box just above `bottom`, centered on cx."""
    f = F(size)
    boxes = [d.textbbox((0, 0), line, font=f) for line in lines]
    w = max(b[2] - b[0] for b in boxes)
    heights = [b[3] - b[1] for b in boxes]
    h = sum(heights) + 2 * (len(lines) - 1)
    x0 = cx - w / 2 - 9
    y0 = bottom - h - 8
    rrect(d, (x0, y0, cx + w / 2 + 9, y0 + h + 8), "white", "#CBD5E1", 1, 9)
    y = y0 + 4
    for line, b, lh in zip(lines, boxes, heights):
        d.text((cx - (b[2] - b[0]) / 2 - b[0], y - b[1]), line, font=f, fill=color)
        y += lh + 2
    return y0


def make_flow():
    W, H = 1800, 1590
    img = Image.new("RGB", (W, H), "#F6F8FB")
    d = ImageDraw.Draw(img)

    d.text((48, 22), "消息交互逻辑图 · 语音控制", font=F(46, True), fill="#0F172A")
    d.text(
        (50, 95),
        "示例：“天猫精灵，家庭助手，关闭客厅插座” → intent=turn_off_plug3   ·   快照 2026-12-25 22:45 CST",
        font=F(21),
        fill="#475569",
    )
    d.text((1404, 48), "当前有效链路", font=F(22, True), fill="#166534")
    rrect(d, (1595, 44, 1750, 94), "#DCFCE7", "#4ADE80", 2, 24)
    d.text((1626, 54), "ACTIVE", font=F(20, True), fill="#166534")

    xs = [40, 290, 540, 790, 1040, 1290, 1540]
    bw, by0, by1 = 230, 130, 310
    cx = [x + bw // 2 for x in xs]
    cards = [
        ("用户 / IN糖3", ["Wi‑Fi 语音输入", "云端 TTS 播报"], "#FFF7E8", "#E2A93B", "#8A5A00"),
        ("阿里云 · 天猫精灵", ["ASR / NLU / TTS", "iap.aligenie.com 技能平台"], "#FFF0E0", "#F59E0B", "#9A3412"),
        ("Tailscale Funnel", ["raspberrypi.tail4c407e", ".ts.net", "443 → 127.0.0.1:8080"], "#F1ECFF", "#8B5CF6", "#5B21B6"),
        ("Pi · bridge", ["tmall-genie-bridge", "uvicorn 127.0.0.1:8080"], "#DBEAFE", "#2563EB", "#1D4ED8"),
        ("Pi · Agent", ["ha-genie-agent", "ws://127.0.0.1:8080/agent"], "#E6F7EB", "#16A34A", "#166534"),
        ("Home Assistant", ["127.0.0.1:8123", "script.genie_command"], "#DDF4FF", "#0284C7", "#075985"),
        ("受控设备", ["插座1 / 插座3 / 台灯", "xiaomi_home 集成"], "#ECFDF5", "#059669", "#065F46"),
    ]
    for i, (title, sub, fill, outline, tcolor) in enumerate(cards):
        rrect(d, (xs[i], by0, xs[i] + bw, by1), fill, outline, 3, 20)
        entries = [(title, F(20 if i != 2 else 19, True), tcolor)]
        entries += [(s, F(13 if i == 2 else 14), "#1E293B") for s in sub]
        lines_center(d, cx[i], (by0 + by1) / 2, entries, 4)

    # Lifelines
    for x in cx:
        yy = by1 + 2
        while yy < 1280:
            d.line([(x, yy), (x, min(yy + 8, 1280))], fill="#94A3B8", width=2)
            yy += 17
        d.ellipse((x - 4, 1276, x + 4, 1284), fill="#94A3B8")

    steps = [
        (0, 1, "#2563EB", ["① 语音 Wi‑Fi → ASR / NLU", "命中 intent=turn_off_plug3"]),
        (1, 2, "#2563EB", ["② HTTPS POST", "/skill/<SKILL_PATH_SECRET>"]),
        (2, 3, "#2563EB", ["③ Funnel 反代", "→ 127.0.0.1:8080"]),
        (3, 4, "#2563EB", ["④ WS /agent: command", "{request_id, intent, text}"]),
        (4, 5, "#2563EB", ["⑤ POST script/genie_command", "?return_response"]),
        (5, 6, "#D97706", ["⑥ switch.turn_off(插座3)", "ON → OFF"]),
        (6, 5, "#16A34A", ["⑦ 动作完成"]),
        (5, 4, "#0F766E", ["⑧ service_response.speech", "“已关闭客厅的插座3。”"]),
        (4, 3, "#0F766E", ["⑨ WS response", "{request_id, speech}"]),
        (3, 2, "#0F766E", ["⑩ HTTP 200", "returnCode: 0 · reply"]),
        (2, 1, "#0F766E", ["11. 转发 reply"]),
        (1, 0, "#7C3AED", ["12. 云端 TTS 播报", "“已关闭客厅的插座3。”"]),
    ]
    for i, (a, b, col, texts) in enumerate(steps):
        y = 370 + i * 78
        arrow(d, [(cx[a], y), (cx[b], y)], col, 4)
        # For leftward arrows the label is centered between the two same columns.
        mx = (cx[a] + cx[b]) / 2
        f = F(15)
        wid = max(d.textbbox((0, 0), t, font=f)[2] for t in texts)
        if wid > abs(cx[a] - cx[b]) - 24:
            print("WARN label wide:", i + 1, wid, abs(cx[a] - cx[b]))
        label(d, mx, y, texts, "#0F172A", 15)

    # Footnote box
    rrect(d, (40, 1300, 1760, 1562), "#FFF9E8", "#E5C078", 3, 22)
    d.text((62, 1312), "读图备注", font=F(24, True), fill="#713F12")
    notes = [
        "① 第一轮必须说「天猫精灵，家庭助手，…」。漏了「家庭助手」会走天猫原生智能家居，可能回复“您还没有绑定设备”。",
        "② 「哪句话 → 哪个 intentName」在阿里云技能平台配置；「intent → 哪个实体」在 HA 的 script.genie_command 的 choose 分支配置。",
        "③ TTS 由阿里云生成。IN糖3 通过 Pi 蓝牙 A2DP 放音乐时听不到 TTS；当前 Pi 蓝牙 Powered:no。",
        "④ 在线测试走同一条 /skill → bridge → Agent → HA 链路，区别是平台请求里不带真机 deviceOpenId。",
        "⑤ 快照：2026-12-25 22:45 CST · bridge / Agent / tailscaled active · agents=1 · push_configured=false",
    ]
    lines_left(d, 66, 1354, [(s, F(17), "#3F3F46") for s in notes], 7)

    out = HERE / "message-flow.png"
    img.save(out)
    print("saved", out, img.size)


def make_network():
    W, H = 1800, 1420
    img = Image.new("RGB", (W, H), "#F6F8FB")
    d = ImageDraw.Draw(img)
    d.text((48, 20), "当前网络拓扑图", font=F(46, True), fill="#0F172A")
    d.text(
        (50, 93),
        "快照 2026-12-25 22:45 CST · 家庭局域网 192.168.31.0/24 · 网关 192.168.31.1",
        font=F(21),
        fill="#475569",
    )
    rrect(d, (1560, 42, 1750, 90), "#E0E7FF", "#818CF8", 2, 22)
    d.text((1588, 49), "运行时拓扑", font=F(20, True), fill="#3730A3")

    # Public / cloud band
    rrect(d, (35, 132, 1765, 420), "#EAF3FF", "#8DB5E5", 3, 24)
    d.text((60, 145), "公网 / Internet", font=F(24, True), fill="#1E4B8F")
    # Cloud nodes
    rrect(d, (55, 190, 555, 395), "#FFF0E0", "#F59E0B", 3, 20)
    d.text((77, 204), "阿里云 · 天猫精灵", font=F(25, True), fill="#9A3412")
    lines_left(d, 77, 246, [
        ("技能平台 iap.aligenie.com · 技能 ID 123801", F(18), "#1E293B"),
        ("ASR / NLU / TTS · 唤醒+调用词「家庭助手」", F(18), "#1E293B"),
        ("openapi.aligenie.com（消息推送 API，待开通）", F(18), "#1E293B"),
    ], 8)

    rrect(d, (630, 190, 1130, 395), "#F1ECFF", "#8B5CF6", 3, 20)
    d.text((652, 204), "Tailscale Funnel", font=F(25, True), fill="#5B21B6")
    lines_left(d, 652, 246, [
        ("raspberrypi.tail4c407e.ts.net", F(18), "#1E293B"),
        ("公网 443 → 127.0.0.1:8080（唯一公网入口）", F(18), "#1E293B"),
        ("tailscaled active · 仅暴露 bridge，不暴露 HA", F(18), "#1E293B"),
    ], 8)

    rrect(d, (1205, 190, 1745, 395), "#F1F5F9", "#94A3B8", 3, 20)
    d.text((1227, 204), "部署 / 管理面（非数据面）", font=F(25, True), fill="#334155")
    lines_left(d, 1227, 246, [
        ("GitHub：51h2mzm/tmall-genie-ha-bridge", F(18), "#1E293B"),
        ("Actions → GHCR 镜像（可选）· main 6a317a1", F(18), "#1E293B"),
        ("Windows 管理机 192.168.31.131", F(18), "#1E293B"),
        ("Chrome → iap.aligenie.com · SSH 22 → Pi", F(18), "#1E293B"),
    ], 8)

    # LAN band
    rrect(d, (35, 455, 1765, 1372), "#F0FBF3", "#7BC49A", 3, 24)
    d.text((1020, 424), "家庭局域网 192.168.31.0/24（Wi-Fi / 有线）", font=F(20, True), fill="#166534")
    d.text((60, 467), "LAN", font=F(24, True), fill="#166534")

    # IN box
    rrect(d, (60, 550, 450, 800), "#FFF7E8", "#E2A93B", 3, 20)
    d.text((82, 566), "天猫精灵 IN糖3", font=F(25, True), fill="#8A5A00")
    lines_left(d, 82, 608, [
        ("Wi-Fi 在线 · 真机测试设备", F(18), "#1E293B"),
        ("语音输入 + 云端 TTS 播报", F(18), "#1E293B"),
        ("deviceOpenId 已存 Pi 的 .env", F(18), "#1E293B"),
        ("（推送目标 GENIE_PUSH_TARGET_ID）", F(16), "#475569"),
    ], 8)

    # Windows box
    rrect(d, (60, 850, 450, 1042), "#F8FAFC", "#94A3B8", 3, 20)
    d.text((82, 864), "Windows 管理机", font=F(23, True), fill="#334155")
    lines_left(d, 82, 905, [
        ("192.168.31.131", F(18), "#1E293B"),
        ("Chrome → iap.aligenie.com", F(18), "#1E293B"),
        ("SSH 22 → Pi（LAN / Tailscale）", F(18), "#1E293B"),
    ], 8)

    # Notes box left bottom
    rrect(d, (60, 1088, 450, 1305), "#FFF9E8", "#E5C078", 2, 18)
    d.text((82, 1100), "当前状态 / 边界", font=F(21, True), fill="#713F12")
    lines_left(d, 82, 1140, [
        ("bridge / Agent / tailscaled：active", F(17), "#3F3F46"),
        ("agents=1 · push_configured=false", F(17), "#3F3F46"),
        ("路由器无端口转发", F(17), "#3F3F46"),
        ("HA 只给本机/局域网访问", F(17), "#3F3F46"),
    ], 7)

    # Pi outer box
    rrect(d, (490, 540, 1400, 1300), "#EEF4FF", "#4F79BA", 4, 22)
    d.text((515, 554), "树莓派 raspberrypi（本机）", font=F(27, True), fill="#1D4ED8")
    # Bridge
    rrect(d, (515, 630, 900, 790), "#DBEAFE", "#2563EB", 3, 16)
    d.text((535, 642), "tmall-genie-bridge.service", font=F(21, True), fill="#1D4ED8")
    lines_left(d, 535, 678, [
        ("uvicorn 127.0.0.1:8080（仅本机监听）", F(18), "#1E293B"),
        ("/skill/<SKILL_PATH_SECRET> · /agent", F(18), "#1E293B"),
        ("/notify · /health · /aligenie/*.txt", F(18), "#1E293B"),
        ("skill_path_secret=true · tmall_token=false", F(16), "#475569"),
    ], 7)

    # Agent
    rrect(d, (515, 830, 900, 950), "#E6F7EB", "#16A34A", 3, 16)
    d.text((535, 842), "ha-genie-agent.service", font=F(21, True), fill="#166534")
    lines_left(d, 535, 878, [
        ("CLOUD_WS_URL=ws://127.0.0.1:8080/agent", F(17), "#1E293B"),
        ("WebSocket 客户端 · 本机回环", F(17), "#1E293B"),
    ], 7)

    # HA
    rrect(d, (515, 985, 900, 1150), "#DDF4FF", "#0284C7", 3, 16)
    d.text((535, 996), "Home Assistant 容器 (Docker)", font=F(21, True), fill="#075985")
    lines_left(d, 535, 1032, [
        ("http://127.0.0.1:8123", F(18), "#1E293B"),
        ("script.genie_command（choose 分支）", F(18), "#1E293B"),
        ("rest_command.tmall_genie_speak", F(18), "#1E293B"),
        ("HA_TOKEN 长期令牌（agent.env）", F(16), "#475569"),
    ], 7)

    # Bluetooth box
    rrect(d, (945, 830, 1375, 950), "#F1F5F9", "#94A3B8", 3, 16)
    d.text((965, 842), "Pi 蓝牙 · A2DP（当前断开）", font=F(21, True), fill="#334155")
    lines_left(d, 965, 878, [
        ("Powered:no · Connected:no（22:45 检查）", F(17), "#1E293B"),
        ("连上 IN糖3 放音乐时，TTS 会听不到", F(17), "#1E293B"),
    ], 7)

    # Legend inside Pi
    lines_left(d, 515, 1170, [
        ("树莓派 192.168.31.209 · Tailscale 100.88.61.40 · 快照 2026-12-25 22:45 CST", F(16), "#475569"),
        ("tmall-genie-bridge / ha-genie-agent / tailscaled active · agents=1 · push_configured=false", F(16), "#475569"),
        ("桥与 Agent 走本机 WS；Agent 用长期令牌调用 HA；Funnel 只转发 8080。", F(16), "#475569"),
    ], 5)

    # Devices
    dev = [
        (1420, 570, 1740, 755, "插座1（主卧）", [
            ("switch.cuco_cn_2027044216", F(14), "#334155"),
            ("_v3_on_p_2_1", F(14), "#334155"),
            ("当前 ON", F(18, True), "#166534"),
        ]),
        (1420, 785, 1740, 970, "插座3（客厅）", [
            ("米家智能插座3", F(15), "#334155"),
            ("switch.cuco_cn_848350796", F(14), "#334155"),
            ("_v3_on_p_2_1", F(14), "#334155"),
            ("当前 ON", F(18, True), "#166534"),
        ]),
        (1420, 1000, 1740, 1230, "台灯（北卧2）", [
            ("欧普智能护眼台灯 Pro", F(15), "#334155"),
            ("light.wo_shi_ou_pu_zhi_neng_hu_", F(13), "#334155"),
            ("yan_tai_deng_pro_ou_pu_zhi_neng_hu_", F(13), "#334155"),
            ("yan_tai_deng_pro", F(13), "#334155"),
            ("当前 OFF（已恢复在线）", F(17, True), "#475569"),
        ]),
    ]
    for x0, y0, x1, y1, title, subs in dev:
        rrect(d, (x0, y0, x1, y1), "#FFFFFF", "#059669", 3, 16)
        d.text((x0 + 18, y0 + 12), title, font=F(22, True), fill="#065F46")
        lines_left(d, x0 + 18, y0 + 48, subs, 5)
    # Arrows
    # voice / TTS between IN and cloud
    arrow(d, [(255, 548), (255, 398)], "#2563EB", 4)
    arrow(d, [(285, 398), (285, 548)], "#7C3AED", 4)
    # ALI -> TS
    arrow(d, [(555, 292), (630, 292)], "#2563EB", 4)
    # TS -> bridge
    arrow(d, [(850, 398), (850, 630)], "#2563EB", 4)
    # bridge -> agent
    arrow(d, [(705, 790), (705, 830)], "#2563EB", 4)
    # agent -> HA
    arrow(d, [(705, 950), (705, 985)], "#2563EB", 4)
    # HA -> devices bus
    # The bus runs just inside the Pi frame, clear of the Bluetooth card.
    d.line([(900, 1067), (1384, 1067)], fill="#2563EB", width=4)
    d.line([(1384, 662), (1384, 1115)], fill="#2563EB", width=4)
    d.ellipse((1378, 1061, 1390, 1073), fill="#2563EB")
    for yy in (662, 877, 1115):
        arrow(d, [(1384, yy), (1420, yy)], "#2563EB", 4, 11)

    # arrow labels
    label(d, 255, 470, ["语音 Wi-Fi → ASR/NLU"], "#1D4ED8", 15)
    label(d, 300, 530, ["云端 TTS（蓝牙连着 Pi 时听不到）"], "#5B21B6", 15)
    label(d, 592, 270, ["HTTPS"], "#1D4ED8", 14)
    label(d, 850, 475, ["HTTPS → 127.0.0.1:8080"], "#1D4ED8", 15)
    label(d, 720, 817, ["WS /agent"], "#1D4ED8", 13)
    label(d, 865, 973, ["HTTP POST /api/services/script/genie_command"], "#1D4ED8", 13)
    label(d, 1050, 1055, ["xiaomi_home 集成"], "#166534", 16)

    # small callout about not effective push, bottom of LAN band
    d.text(
        (505, 1307),
        "预置未生效：HA rest_command.tmall_genie_speak → HTTPS /notify（Bearer NOTIFY_SECRET）→ Funnel → bridge → push.py → openapi.aligenie.com",
        font=F(16),
        fill="#7C2D12",
    )
    d.text(
        (505, 1331),
        "当前 push_configured=false → /notify 返回 503；公网只有 Funnel 443 → 127.0.0.1:8080；路由器无端口转发；HA 8123 不暴露公网。",
        font=F(16),
        fill="#334155",
    )

    out = HERE / "network-topology.png"
    img.save(out)
    print("saved", out, img.size)


if __name__ == "__main__":
    make_flow()
    make_network()
