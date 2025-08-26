#!/usr/bin/env python3
# -*- coding: gbk -*-
"""
display_svg.py

功能：将指定 SVG 图像投射到 AR 眼镜，20 秒后自动清屏。
依赖：pip install pillow pyserial cairosvg tqdm
"""

import sys
import time
import io
import serial
from PIL import Image
import cairosvg
from tqdm import tqdm

# 显示屏分辨率
SCREEN_WIDTH = 640
SCREEN_HEIGHT = 480

# 串口参数
SERIAL_PORT = "/dev/ttyACM0"
BAUD_RATE = 921600

def image_to_pixel_data(img: Image.Image) -> bytearray:
    """
    将 Pillow 图像转换为 4-bit 灰度像素数据并打包为字节流。
    """
    # 尺寸调整
    if img.size != (SCREEN_WIDTH, SCREEN_HEIGHT):
        img = img.resize((SCREEN_WIDTH, SCREEN_HEIGHT), Image.Resampling.LANCZOS)
    # 转为 8 位灰度
    if img.mode != 'L':
        img = img.convert('L')
    # 镜像翻转
    img = img.transpose(Image.FLIP_LEFT_RIGHT)
    pixels = list(img.getdata())
    packed = bytearray()
    for i in range(0, len(pixels), 2):
        p1 = pixels[i] // 16
        p2 = pixels[i+1] // 16
        packed.append((p1 << 4) | p2)
    return packed

def open_serial(port: str, baud: int) -> serial.Serial:
    """
    打开串口，返回 Serial 对象。
    """
    return serial.Serial(
        port=port,
        baudrate=baud,
        timeout=5,
        bytesize=serial.EIGHTBITS,
        parity=serial.PARITY_NONE,
        stopbits=serial.STOPBITS_ONE
    )

def send_frame(ser: serial.Serial, pixel_data: bytearray):
    """
    完整握手 + 传输一帧图像数据 + 等待完成信号。
    """
    # 1. 等待 ESP32_READY
    print("? 等待 ESP32_READY ...")
    while True:
        line = ser.readline().decode('utf-8', errors='ignore').strip()
        if line == "ESP32_READY":
            break

    # 2. 发送 START\n
    ser.write(b'START\n')

    # 3. 发送图像数据
    total = len(pixel_data)
    print(f"? 开始上传图像数据，共 {total} 字节")
    with tqdm(total=total, unit='B', unit_scale=True, desc="上传进度") as pbar:
        for i in range(0, total, 1024):
            chunk = pixel_data[i:i+1024]
            ser.write(chunk)
            pbar.update(len(chunk))

    # 4. 等待 DISPLAY_COMPLETE 或 ESP32_READY
    print("? 等待显示完成信号 ...")
    while True:
        resp = ser.readline().decode('utf-8', errors='ignore').strip()
        if resp in ("DISPLAY_COMPLETE", "ESP32_READY"):
            print(f"? 接收完成信号: {resp}")
            break

def display_svg(svg_path: str, duration: int = 20):
    """
    将 SVG 渲染为 640×480 灰度图并投射，duration 秒后清屏。
    """
    # 1. SVG → PNG bytes
    print(f"? 渲染 SVG: {svg_path}")
    png_bytes = cairosvg.svg2png(
        url=svg_path,
        output_width=SCREEN_WIDTH,
        output_height=SCREEN_HEIGHT
    )

    # 2. PNG bytes → Pillow Image
    img = Image.open(io.BytesIO(png_bytes)).convert('L')

    # 3. Image → pixel data
    pixel_data = image_to_pixel_data(img)

    # 4. 串口打开并发送帧
    ser = open_serial(SERIAL_PORT, BAUD_RATE)
    send_frame(ser, pixel_data)

    # 5. 等待 duration 秒
    print(f"? 等待 {duration} 秒 ...")
    time.sleep(duration)

    # 6. 清屏（全黑帧）
    print("? 清屏中 ...")
    clear_img = Image.new('1', (SCREEN_WIDTH, SCREEN_HEIGHT), 0)
    clear_data = image_to_pixel_data(clear_img)
    send_frame(ser, clear_data)
    ser.close()
    print("? 完成，屏幕已清空。")

if __name__ == "__main__":
    svg = sys.argv[1] if len(sys.argv) > 1 else "/home/arglasses/iot/maili.svg"
    display_svg(svg, duration=20)


