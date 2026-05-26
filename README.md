# 小米手环心率监测

通过 BLE 直连小米手环，实时读取心率数据，前端以 Three.js 粒子球体动画呈现。支持 OBS 直播叠加。

## 硬件要求

- 小米手环（支持 Mi Band / Mi Smart Band 系列）
- 电脑支持 BLE（蓝牙 4.0+）
- Windows 用户需确保蓝牙已开启

## 快速开始

```bash
pip install -r requirements.txt
python main.py
```

浏览器访问：

| 路由 | 用途 |
|:---|:---|
| `/` | 主页 — 粒子球体 + 心率数字 |
| `/zone` | 心率区间页 |
| `/obs` | OBS 直播叠加（透明背景、无粒子） |
| `/random` | 随机配色+动画，每次刷新不同组合 |

## 定制

所有视觉参数通过 URL query string 传入：

```
http://127.0.0.1:8000/?preset=galaxy&anim=cosmic&speed=0.5&count=20000&lines=true
```

完整参数说明见 `可调参数表.md`。

### 快速预览

```
# 随机组合
http://127.0.0.1:8000/random

# 银河 + 宇宙呼吸
http://127.0.0.1:8000/?preset=galaxy&anim=cosmic

# OBS 粉色大粒子
http://127.0.0.1:8000/obs?preset=pink&size=0.3
```

## 数据流

```
小米手环 ←→ BLE (bleak) ←→ Python/FastAPI ←→ WebSocket ←→ HTML/Three.js
```

心率数据实时推送，关闭网页即丢弃，不做持久化存储。
