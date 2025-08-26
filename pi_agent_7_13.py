#!/usr/bin/env python3
# -*- coding: gbk -*-
import asyncio, json, websockets, pyaudio, os, traceback

AUDIO_HOST = os.getenv("AUDIO_HOST", "127.0.0.1")
AUDIO_PORT = int(os.getenv("AUDIO_PORT", 6006))
WS_URI     = f"ws://{AUDIO_HOST}:{AUDIO_PORT}/ws"

CHUNK   = 1024
FORMAT  = pyaudio.paInt16
CHANNELS= 1
RATE    = 16000

def video_streaming():
    print("[Pi]  video_streaming() placeholder 被调用")

def take_a_photo():
    print("[Pi]  take_a_photo() placeholder 被调用")

async def send_audio(ws):
    pa = pyaudio.PyAudio()
    stream = pa.open(format=FORMAT, channels=CHANNELS,
                     rate=RATE, input=True,
                     frames_per_buffer=CHUNK)
    try:
        print("[Pi]  开始发送音频")
        while True:
            data = stream.read(CHUNK, exception_on_overflow=False)
            await ws.send(data)          # binary frame
    except Exception as e:
        print("[Pi]  audio loop error:", e)
        traceback.print_exc()
    finally:
        stream.stop_stream(); stream.close(); pa.terminate()

async def recv_cmd(ws):
    async for msg in ws:                 # text frame
        try:
            cmd = json.loads(msg).get("cmd")
            if cmd == "video":
                video_streaming()
            elif cmd == "photo":
                take_a_photo()
            else:
                print("[Pi]  未知指令:", msg)
        except Exception:
            print("[Pi]  解析指令失败", msg)

async def main():
    while True:  # 自动重连
        try:
            print(f"[Pi]  连接 {WS_URI}")
            async with websockets.connect(WS_URI, ping_interval=20) as ws:
                await asyncio.gather(send_audio(ws), recv_cmd(ws))
        except Exception as e:
            print("[Pi]  连接断开，5 秒后重连 ->", e)
            await asyncio.sleep(5)

asyncio.run(main())
