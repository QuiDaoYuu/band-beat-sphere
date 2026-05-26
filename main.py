import asyncio
import random
from contextlib import asynccontextmanager

from bleak import BleakScanner, BleakClient
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, RedirectResponse
import uvicorn

@asynccontextmanager
async def lifespan(app: FastAPI):
    asyncio.create_task(ble_scan_and_connect())
    yield


app = FastAPI(title="小米手环心率监测", lifespan=lifespan)

# BLE UUIDs
HEART_RATE_SERVICE_UUID = "0000180d-0000-1000-8000-00805f9b34fb"
HEART_RATE_CHAR_UUID = "00002a37-0000-1000-8000-00805f9b34fb"

# 全局状态
connected_clients: list[WebSocket] = []
latest_heart_rate: int | None = None
ble_connection_status = "disconnected"  # disconnected | scanning | connecting | connected


def parse_heart_rate(data: bytes) -> int:
    """解析 BLE 心率测量数据"""
    flags = data[0]
    fmt_is_uint16 = flags & 0x01
    if fmt_is_uint16:
        return int.from_bytes(data[1:3], byteorder="little")
    return data[1]


def get_zone(bpm: int) -> tuple[str, str]:
    """返回 (区间名称, 颜色)"""
    if bpm < 60:
        return "静息", "#3b82f6"
    elif bpm < 100:
        return "正常", "#22c55e"
    elif bpm < 140:
        return "偏高", "#f97316"
    else:
        return "警戒", "#ef4444"


async def broadcast(message: dict):
    """向所有连接的 WebSocket 客户端广播消息"""
    dead: list[WebSocket] = []
    for ws in connected_clients:
        try:
            await ws.send_json(message)
        except Exception:
            dead.append(ws)
    for ws in dead:
        connected_clients.remove(ws)


def notification_handler(sender: int, data: bytearray):
    """BLE 心率通知回调"""
    global latest_heart_rate
    bpm = parse_heart_rate(bytes(data))
    latest_heart_rate = bpm
    zone, color = get_zone(bpm)
    asyncio.create_task(broadcast({
        "type": "heart_rate",
        "bpm": bpm,
        "zone": zone,
        "color": color,
    }))


async def ble_scan_and_connect():
    """扫描并连接小米手环"""
    global ble_connection_status

    ble_connection_status = "scanning"
    await broadcast({"type": "status", "status": "scanning", "message": "正在搜索小米手环..."})

    device = await BleakScanner.find_device_by_filter(
        lambda d, ad: d.name and ("mi band" in d.name.lower() or "mi smart band" in d.name.lower())
    )

    if not device:
        ble_connection_status = "disconnected"
        await broadcast({"type": "status", "status": "disconnected", "message": "未找到小米手环，5秒后重试..."})
        await asyncio.sleep(5)
        asyncio.create_task(ble_scan_and_connect())
        return

    ble_connection_status = "connecting"
    await broadcast({"type": "status", "status": "connecting", "message": f"正在连接 {device.name}..."})

    async with BleakClient(device) as client:
        ble_connection_status = "connected"
        await broadcast({"type": "status", "status": "connected", "message": f"已连接 {device.name}"})

        await client.start_notify(HEART_RATE_CHAR_UUID, notification_handler)
        while client.is_connected:
            await asyncio.sleep(1)

    # 断开后重连
    ble_connection_status = "disconnected"
    await broadcast({"type": "status", "status": "disconnected", "message": "连接已断开，5秒后重试..."})
    await asyncio.sleep(5)
    asyncio.create_task(ble_scan_and_connect())


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    connected_clients.append(ws)

    # 发送当前状态
    status_messages = {
        "scanning": ("scanning", "正在搜索小米手环..."),
        "connecting": ("connecting", "正在连接..."),
        "connected": ("connected", "已连接"),
        "disconnected": ("disconnected", "未连接"),
    }
    status_msg = status_messages.get(ble_connection_status, ("disconnected", "未连接"))
    await ws.send_json({"type": "status", "status": status_msg[0], "message": status_msg[1]})

    if latest_heart_rate is not None:
        zone, color = get_zone(latest_heart_rate)
        await ws.send_json({
            "type": "heart_rate",
            "bpm": latest_heart_rate,
            "zone": zone,
            "color": color,
        })

    try:
        while True:
            await ws.receive_text()  # keep-alive
    except WebSocketDisconnect:
        connected_clients.remove(ws)


@app.get("/", response_class=HTMLResponse)
async def root():
    with open("templates/index.html", encoding="utf-8") as f:
        return f.read()


@app.get("/zone", response_class=HTMLResponse)
async def zone_page():
    with open("templates/zone.html", encoding="utf-8") as f:
        return f.read()


@app.get("/obs", response_class=HTMLResponse)
async def obs_page():
    with open("templates/obs.html", encoding="utf-8") as f:
        return f.read()


@app.get("/random")
async def random_page():
    presets = ["space", "pink", "aurora", "ember", "ice", "purple",
               "sunset", "ocean", "forest", "lava", "galaxy", "sunrise", "neon"]
    anims = ["tidal", "pulse", "breathe", "shimmer", "surge",
             "drift", "whisper", "lull", "ripple", "cosmic"]
    speed = round(random.uniform(0.3, 1.2), 2)
    count = random.choice([5000, 8000, 12000, 15000, 20000, 25000])
    lines = random.choice([True, False])

    params = f"preset={random.choice(presets)}&anim={random.choice(anims)}&speed={speed}&count={count}&lines={str(lines).lower()}"
    return RedirectResponse(f"/?{params}")


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
