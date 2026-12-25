# 天猫精灵私域技能意图配置（可直接抄）

技能调用词建议：**家庭助手**

在 <https://iap.aligenie.com/> 的私域技能“语音交互模型”里创建以下意图。当前 POC 不需要给这些意图添加参数/槽位，示例语料可以直接复制。

> 平台限制：单轮对话表达**只接受中文、英文和空格**，数字/标点会被拒绝（提示“例句仅支持中英文输入和空格”）。
> 因此下面的例句把“插座1”改写成了“插座一”等；真机说的句子仍可以用日常说法。

| 意图名 | 示例语料 |
|---|---|
| `welcome` | 你好；家庭助手；打开家庭助手 |
| `query_env` | 查询温湿度；家里温湿度；客厅和主卧温度多少；现在温度多少；湿度多少 |
| `query_plug1_power` | 插座功率；插座现在多少瓦；插座温度多少；小太阳功率；小太阳现在多少瓦 |
| `turn_on_plug1` | 打开插座一；打开小太阳；把插座一打开；开启插座一；打开插座 |
| `turn_off_plug1` | 关闭插座一；关掉小太阳；把插座一关掉；关闭小太阳；关掉插座一 |
| `turn_on_plug3` | 打开客厅插座；打开插座三；开启客厅插座；把客厅插座打开 |
| `turn_off_plug3` | 关闭客厅插座；关闭插座三；关掉客厅插座；把客厅插座关掉 |
| `query_plug3_power` | 查询客厅插座功率；插座三功率；客厅插座多少瓦；客厅插座温度多少 |
| `turn_on_lamp` | 打开台灯；打开卧室台灯；把台灯打开；开启台灯 |
| `turn_off_lamp` | 关闭台灯；关闭卧室台灯；把台灯关掉；关掉台灯 |
| `test` | 测试通知；发送测试通知；测试一下 |
| `fallback` | 随便；不知道；闲聊 |

## 设备与区域映射（HA）

| 设备 | HA 区域 | 开关/灯实体 | 读写传感器 |
|---|---|---|---|
| 插座1 | 主卧 | `switch.cuco_cn_2027044216_v3_on_p_2_1` | `sensor.cuco_cn_2027044216_v3_electric_power_p_11_2` / `..._temperature_p_12_2` |
| 插座3（米家智能插座3） | 客厅 | `switch.cuco_cn_848350796_v3_on_p_2_1` | `sensor.cuco_cn_848350796_v3_electric_power_p_11_2` / `..._temperature_p_12_2` |
| 台灯（欧普智能护眼台灯 Pro） | 北卧2 | `light.wo_shi_ou_pu_zhi_neng_hu_yan_tai_deng_pro_ou_pu_zhi_neng_hu_yan_tai_deng_pro` | — |

对应逻辑在 HA 的 `scripts.yaml` → `script.genie_command` 的 `choose` 分支里（仓库副本
`ha/genie_command.yaml`）；平台只负责把例句匹配成意图标识。

## 当前进度（2026-12-25 21:22）

- 平台此前已确认创建：`welcome`、`query_env`、`query_plug1_power`、`turn_on_plug1`。
- HA 脚本本次新增并已验证：`turn_on_plug3`、`turn_off_plug3`、`query_plug3_power`（实测开关可从 ON→OFF→ON，功率查询正常）；新增 `turn_on_lamp`、`turn_off_lamp`（台灯实体当前 `unavailable`，未能实测）。
- 平台端还需创建/补上 `turn_off_plug1`（若尚未建）、`turn_on_plug3`、`turn_off_plug3`、`query_plug3_power`、`turn_on_lamp`、`turn_off_lamp` 这些意图。
- 已点击“语音交互模型训练”（提示“触发成功”）。
- 在线测试输入 `家庭助手查询温湿度` 成功：意图 `query_env`，返回真实客厅/主卧温湿度。
- `test` / `fallback` 仍暂缓。

## 训练与在线测试

- 保存意图后，进入任一意图的编辑页，点右上角 **语音交互模型训练**；提示“触发成功”后需要等待训练生效。
- 训练生效前在线测试会返回“对不起，我暂时还不支持这项功能”，意图显示 `null`。
- 训练生效后在线测试输入 `家庭助手查询温湿度`（不加空格），会显示意图 `query_env` 和 HA 返回的播报文本。

## 默认意图

把默认意图设为 `fallback`。  
如果平台页面不接受“默认意图 = fallback”，就设成 `welcome`，并在真机上验证未命中时不会误触发控制。

## 服务地址

```text
https://raspberrypi.tail4c407e.ts.net/skill/<SKILL_PATH_SECRET>
```

## 真机测试句子

```text
天猫精灵，家庭助手，查询温湿度
天猫精灵，家庭助手，插座1功率
天猫精灵，家庭助手，测试通知
```

控制类测试请在你确认安全后再说：

```text
天猫精灵，家庭助手，关闭卧室插座
天猫精灵，家庭助手，打开客厅插座
天猫精灵，家庭助手，关闭客厅插座
天猫精灵，家庭助手，打开台灯
天猫精灵，家庭助手，关闭台灯
```

## 平台检查点

- 服务部署选择“自建服务”；
- 域名验证文件放到 `cloud/static/aligenie/` 并重新部署；
- 私域技能测试设备里加入 IN糖3；
- 如果平台要求“鉴权 token”，这一阶段可以先不启用；路径中的 `SKILL_PATH_SECRET` 已经起到访问控制作用；
- 如果平台有“安全模式/加密请求”开关，POC 阶段先关闭。
