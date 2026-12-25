import base64
from pathlib import Path

HERE = Path(__file__).resolve().parent


def b64(name: str) -> str:
    return base64.b64encode((HERE / name).read_bytes()).decode("ascii")


TPL = r"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>天猫精灵 × Home Assistant · 当前架构图</title>
<style>
  :root { color-scheme: light; --ink:#0f172a; --muted:#475569; --line:#cbd5e1; }
  * { box-sizing: border-box; }
  html { scroll-behavior: smooth; }
  body { margin:0; font-family:"Microsoft YaHei","Segoe UI",system-ui,sans-serif;
         background:#eef2f7; color:var(--ink); line-height:1.6; }
  header { background:linear-gradient(125deg,#0f172a 0%,#1e3a8a 100%); color:#fff;
           padding:38px clamp(24px,4vw,64px) 30px; }
  .eyebrow { font-size:14px; letter-spacing:.12em; color:#bfdbfe; }
  h1 { margin:8px 0 8px; font-size:clamp(28px,3.4vw,46px); line-height:1.2; }
  .sub { color:#dbeafe; font-size:16px; }
  .chips { display:flex; flex-wrap:wrap; gap:8px; margin-top:18px; }
  .chip { border:1px solid rgba(191,219,254,.45); background:rgba(15,23,42,.24);
          padding:5px 12px; border-radius:999px; font-size:14px; color:#eff6ff; }
  .chip.warn { border-color:#fcd34d; color:#fef3c7; }
  nav { position:sticky; top:0; z-index:10; background:rgba(255,255,255,.93);
        backdrop-filter:blur(8px); border-bottom:1px solid var(--line); padding:11px clamp(24px,4vw,64px); }
  nav a { color:#1d4ed8; text-decoration:none; font-weight:700; margin-right:24px; }
  nav a:hover { text-decoration:underline; }
  main { padding:28px clamp(20px,4vw,64px) 48px; max-width:1920px; margin:0 auto; }
  section { margin:0 0 44px; }
  .section-head { display:flex; align-items:baseline; flex-wrap:wrap; gap:10px 18px; margin-bottom:12px; }
  h2 { font-size:clamp(23px,2.1vw,32px); margin:0; }
  .hint { color:var(--muted); font-size:14px; }
  figure { margin:0; border:1px solid var(--line); border-radius:14px; overflow:hidden;
           background:#fff; box-shadow:0 12px 30px rgba(15,23,42,.09); }
  figure img { display:block; width:100%; height:auto; cursor:zoom-in; }
  figure img.zoom { width:auto; max-width:none; cursor:zoom-out; }
  .scrollbox { overflow:auto; max-height:none; }
  .tools { display:flex; gap:16px; margin-top:10px; font-size:14px; }
  .tools a { color:#1d4ed8; }
  footer { color:#475569; font-size:14px; padding:0 clamp(24px,4vw,64px) 40px; }
  code { background:#e2e8f0; border-radius:4px; padding:1px 5px; }
  @media print {
    body { background:#fff; } nav,.tools { display:none; }
    header { -webkit-print-color-adjust:exact; print-color-adjust:exact; }
    figure { box-shadow:none; break-inside:avoid; }
  }
</style>
</head>
<body>
<header>
  <div class="eyebrow">当前状态 · ARCHITECTURE DIAGRAMS</div>
  <h1>天猫精灵 × Home Assistant 架构图</h1>
  <div class="sub">状态快照 2026-12-25 22:45 CST · 家庭助手技能 ID 123801 · 真机 IN糖3</div>
  <div class="chips">
    <span class="chip">tmall-genie-bridge · active</span>
    <span class="chip">ha-genie-agent · active</span>
    <span class="chip">tailscaled · active</span>
    <span class="chip">agents=1</span>
    <span class="chip warn">push_configured=false</span>
    <span class="chip warn">Pi 蓝牙 Powered:no</span>
    <span class="chip">插座1 ON · 插座3 ON · 台灯 OFF</span>
  </div>
</header>
<nav>
  <a href="#flow">① 消息交互逻辑</a>
  <a href="#topology">② 网络拓扑</a>
  <a href="#notes">读图备注</a>
</nav>
<main>
  <section id="flow">
    <div class="section-head">
      <h2>① 消息交互逻辑图 · 语音控制</h2>
      <span class="hint">示例：天猫精灵，家庭助手，关闭客厅插座 → turn_off_plug3 → HA → 插座3 OFF</span>
    </div>
    <div class="scrollbox">
      <figure>
        <img src="data:image/png;base64,__FLOW__" alt="消息交互逻辑图：用户对 IN糖3 说关闭客厅插座，经阿里云、Tailscale Funnel、Pi bridge、Agent 到 Home Assistant，再调用插座3并原路返回 TTS"
             onclick="this.classList.toggle('zoom')">
      </figure>
    </div>
    <div class="tools"><a href="message-flow.png" target="_blank">打开原图 PNG</a>
      <span>点击图片可切换 1:1 查看</span></div>
  </section>
  <section id="topology">
    <div class="section-head">
      <h2>② 当前网络拓扑图</h2>
      <span class="hint">家庭局域网 192.168.31.0/24 · 公网唯一入口 Tailscale Funnel 443</span>
    </div>
    <div class="scrollbox">
      <figure>
        <img src="data:image/png;base64,__TOPOLOGY__" alt="网络拓扑：阿里云、Tailscale Funnel、树莓派上的 bridge/Agent/Home Assistant、IN糖3、插座1、插座3、台灯"
             onclick="this.classList.toggle('zoom')">
      </figure>
    </div>
    <div class="tools"><a href="network-topology.png" target="_blank">打开原图 PNG</a>
      <span>点击图片可切换 1:1 查看</span></div>
  </section>
  <section id="notes">
    <div class="section-head"><h2>读图备注</h2></div>
    <ul style="margin:0;padding-left:22px;max-width:1240px">
      <li><b>唤醒/调用词：</b>第一轮要说“天猫精灵，家庭助手，……”。漏了“家庭助手”会走天猫原生智能家居，可能得到“您还没有绑定设备”的回复。</li>
      <li><b>两层映射：</b>“哪句话 → 哪个 intentName”在阿里云技能平台配置；“intentName → 哪个 HA 实体”在 HA 的 <code>script.genie_command</code> 的 choose 分支配置。</li>
      <li><b>TTS：</b>由阿里云生成。IN糖3 通过 Pi 蓝牙 A2DP 放音乐时听不到 TTS；快照时 Pi 蓝牙已关闭（Powered:no）。</li>
      <li><b>主动播报：</b>路径已预置，但 push_configured=false，所以 /notify 现在返回 503；需开通“消息推送_定制机版”并配置 GENIE_PUSH_*。</li>
      <li><b>网络边界：</b>公网只有 Tailscale Funnel 443 → Pi 的 127.0.0.1:8080；路由器无端口转发；HA 的 8123 不暴露公网。</li>
    </ul>
  </section>
</main>
<footer>
  来源：docs/ARCHITECTURE.md · 生成时间 2026-12-25 · 所有图片内嵌在本 HTML 中，可离线打开
</footer>
</body>
</html>
"""

html = TPL.replace("__FLOW__", b64("message-flow.png")).replace("__TOPOLOGY__", b64("network-topology.png"))
out = HERE / "architecture.html"
out.write_text(html, encoding="utf-8")
print("saved", out, out.stat().st_size)
