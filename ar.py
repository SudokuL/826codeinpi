#!/usr/bin/env python3
# -*- coding: gbk -*-
import os
import time
import serial
from PIL import Image, ImageDraw, ImageFont
import textwrap
from tqdm import tqdm

# 默认参数
SCREEN_WIDTH = 640
SCREEN_HEIGHT = 480
SERIAL_PORT = "/dev/ttyACM0"
BAUD_RATE = 921600
FONT_PATH = "/home/arglasses/iot/msyh.ttc"
FONT_SIZE = 80
MAX_CHARS = 8
DELAY = 0.0
ROW_COUNT = 3  # 行数超参数，可调整

def image_to_pixel_data(img):
    if img.size != (SCREEN_WIDTH, SCREEN_HEIGHT):
        img = img.resize((SCREEN_WIDTH, SCREEN_HEIGHT), Image.Resampling.LANCZOS)
    if img.mode != 'L':
        img = img.convert('L')
    img = img.transpose(Image.FLIP_LEFT_RIGHT)
    pixels = list(img.getdata())
    packed = bytearray()
    for i in range(0, len(pixels), 2):
        p1 = pixels[i] // 16
        p2 = pixels[i+1] // 16
        packed.append((p1 << 4) | p2)
    return packed

def text_to_pixel_data_multi(lines, font_path, font_size):
    img = Image.new('1', (SCREEN_WIDTH, SCREEN_HEIGHT), 0)
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype(font_path, font_size)
    except:
        font = ImageFont.load_default()
    step = SCREEN_HEIGHT // (len(lines) + 1)
    for idx, line in enumerate(lines):
        y = step * (idx + 1)
        draw.text((SCREEN_WIDTH//2, y), line, font=font, fill=1, anchor='mm')
    return image_to_pixel_data(img)

def open_serial(port, baud):
    return serial.Serial(port=port, baudrate=baud, timeout=5,
                         bytesize=serial.EIGHTBITS,
                         parity=serial.PARITY_NONE,
                         stopbits=serial.STOPBITS_ONE)

def send_frame(ser, pixel_data):
    # 等待READY
    print("? 等待 ESP32_READY ...")
    while True:
        line = ser.readline().decode('utf-8', errors='ignore').strip()
        if not line:
            continue
        print(f"  <- {line}")
        if line == "ESP32_READY":
            break
    # 发START
    ser.write(b'START\n')
    # 直接发送数据，无需ACK_START
    total = len(pixel_data)
    print(f"? 上传 {total} 字节图像数据")
    with tqdm(total=total, unit='B', unit_scale=True) as pbar:
        for i in range(0, total, 1024):
            chunk = pixel_data[i:i+1024]
            ser.write(chunk)
            pbar.update(len(chunk))
    # 等待完成信号 DISPLAY_COMPLETE 或 READY
    print("? 等待完成信号 ...")
    while True:
        resp = ser.readline().decode('utf-8', errors='ignore').strip()
        if not resp:
            continue
        print(f"  <- {resp}")
        if resp in ("DISPLAY_COMPLETE", "ESP32_READY"):
            print("? 显示完成")
            break

def ar(text, font_path=FONT_PATH, font_size=FONT_SIZE,
       max_chars=MAX_CHARS, delay=DELAY,
       serial_port=SERIAL_PORT, baud_rate=BAUD_RATE,
       row_count=ROW_COUNT):
    chunks = textwrap.wrap(text, max_chars)
    ser = open_serial(serial_port, baud_rate)
    i = 0
    while i < len(chunks):
        lines = chunks[i:i+row_count]
        for j, ln in enumerate(lines):
            print(f"? 段 {i+j+1}/{len(chunks)}: '{ln}'")
        data = text_to_pixel_data_multi(lines, font_path, font_size)
        send_frame(ser, data)
        i += row_count
        if i < len(chunks):
            print(f"? 等待 {delay}s ...")
            time.sleep(delay)
    # 清屏
    print("? 清屏 ...")
    blank = [""] * row_count
    data = text_to_pixel_data_multi(blank, font_path, 1)
    send_frame(ser, data)
    ser.close()
    print("? 全部完成，屏幕清空。")

if __name__ == "__main__":
    ar("你好AR眼镜，这是一段测试，采用灵活握手协议，无需ACK_START，直接识别READY。", row_count=3)
