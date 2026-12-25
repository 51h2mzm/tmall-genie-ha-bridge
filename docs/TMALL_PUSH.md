# 天猫精灵消息推送（HA 主动播报）操作清单

这一步在语音输入/POC 打通之后做；需要天猫精灵技能平台的审核。
## 1. 申请能力

1. 打开 <https://iap.aligenie.com/>，进入已创建的私域技能；
2. 在“后端服务 → 能力权限管理”里申请 **消息推送_定制机版**（页面也可能写“消息推送（定制机和个人技能专用）”）；
3. 申请通过后，创建语音播报消息模板。

> 不要选“消息推送（普通版）”：官方文档说明普通版只适用于**带屏**自定义语音技能和安卓 APP，IN糖3 无屏用不了。
> 定制机版对个人技能（私域分享）开放，但开通后该技能不能再分享给他人。
> 文档：<https://www.yuque.com/qw5nze/wef5x3/bnkymg>

## 2. 创建播报模板

- 模板正文里放占位符，写法以平台模板编辑器提示为准（教程示例是 `$(content)`，不是 `${content}`）；
  桥默认在 `PlaceHolder` 里发送 key=`content`（可用 `GENIE_PUSH_PLACEHOLDER` 改成同名）；
- 记录审核通过后的 **模板 ID**、**技能 ID**；
- 若页面上显示 **OrganizationId** 也记录它（仅 `*_UNION_ID` 目标类型必填，`DEVICE_OPEN_ID` 官方文档标为可选）。

“消息推送”和“语音播报模板”通常是两个审核点，具体页面名称以平台为准。

## 3. 获取推送目标

云端桥会在每次技能请求里记录 `deviceOpenId`。先对 IN糖3 说一次：

```text
天猫精灵，家庭助手，查询温湿度
```

然后在桥日志里找（`sudo journalctl -u tmall-genie-bridge -f`）：

```text
skill intent=query_env deviceOpenId=...
```

把该值作为 `GENIE_PUSH_TARGET_ID` 显式写入 `.env`（推荐：桥只在进程内记最近一次 `deviceOpenId`，重启会丢）。
云端桥默认目标类型是 `DEVICE_OPEN_ID`。smoke test 用的 `smoke-test-device` 不会被记成真实目标。

如果使用用户级 openId/unionId，也可以把 `GENIE_PUSH_TARGET_TYPE` 改成 `USER_OPEN_ID` 或 `USER_UNION_ID`，并填对应的 id。

## 4. 获取应用密钥

技能应用平台的应用详情里有：

- `GENIE_PUSH_ACCESS_KEY`
- `GENIE_PUSH_ACCESS_SECRET`
- `GENIE_PUSH_SKILL_ID`：技能 ID，接口里的 `EncodeKey`
- `GENIE_PUSH_ORG_ID`：组织 ID（仅 `*_UNION_ID` 目标类型必填；页面有就填）
- `GENIE_PUSH_TEMPLATE_ID`：上一步的模板 ID

这些值只放在桥的环境变量文件里（当前是 `/home/pi/tmall-genie-ha-bridge/.env`），不要写进 Git 或 HA 配置。

## 5. 配置桥与 HA

在 `/home/pi/tmall-genie-ha-bridge/.env` 追加以下内容，然后执行 `sudo systemctl restart tmall-genie-bridge`：

```text
GENIE_PUSH_ACCESS_KEY=...
GENIE_PUSH_ACCESS_SECRET=...
GENIE_PUSH_TEMPLATE_ID=...
GENIE_PUSH_SKILL_ID=...
GENIE_PUSH_PLACEHOLDER=content
GENIE_PUSH_IS_DEBUG=true
GENIE_PUSH_TARGET_TYPE=DEVICE_OPEN_ID
GENIE_PUSH_TARGET_ID=...
# 仅目标类型为 *_UNION_ID 时必填：
# GENIE_PUSH_ORG_ID=...
```

`GENIE_PUSH_IS_DEBUG=true` 适用于私域/未发布调试阶段；正式发布后按平台要求改。

确保 `.env` 里已有 `NOTIFY_SECRET`（本机已有）。HA 侧已经在 2026-12-25 预置：

- `configuration.yaml`：`rest_command.tmall_genie_speak`（URL 和 Authorization 分别用 `!secret tmall_notify_url`、`!secret tmall_notify_auth`）
- `scripts.yaml`：`genie_speak`
- `secrets.yaml`：`tmall_notify_url`（桥的 `/notify` 地址）、`tmall_notify_auth`（`Bearer <NOTIFY_SECRET>`）

`ha/push_notify.yaml` 是同样的配置模板，可用于其他 HA 实例。配好 `GENIE_PUSH_*` 之前调用会收到桥的 503（预期）。配置完成后调用：

```yaml
service: script.genie_speak
data:
  message: "客厅温度过高，请检查。"
```

## 6. 验证顺序

1. 技能请求日志里能看到 `deviceOpenId`；
2. `GET https://raspberrypi.tail4c407e.ts.net/health` 返回 `push_configured: true`；
3. 先在 HA 里手动调用 `script.genie_speak`；
4. 看桥日志（`sudo journalctl -u tmall-genie-bridge -f`）的 `[PUSH]`/错误信息；
5. 如果推送失败，检查模板审核状态、`IsDebug`、目标类型/ID、AccessKey 权限。

## 备注

- 私域/未正式发布期间通常保持 `GENIE_PUSH_IS_DEBUG=true`；
- 没有推送模板 ID 或能力未审核时，`/notify` 会返回 503；
- 推送仍然是阿里云链路，不是本地语音输出；
- 如果只需要“同步回答”，不需要消息推送；只有 HA 主动发起播报才需要。
