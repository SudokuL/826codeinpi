#!/usr/bin/env python3 
# -*- coding: utf-8 -*-
"""
fake_ar_cn.py
极简版 AR 文本模拟：三行 × 每行 8 字（不足以全角空格补齐），居中显示，亮绿字 + 暗绿背景。
- 连续生成 PNG 并覆盖同一路径上一帧，模拟 AR 屏幕刷新；
- 仅保留最小必要参数：text, output, fps；
- 自动搜索常见中文字体以避免乱码；若都找不到，则回退默认字体（可能不含中文）；
  可通过环境变量 FAKE_AR_FONT 指定字体路径而不改变函数签名。
- 当文本长度 > 24 时，自动分页（每页 24 字），按固定停留时长轮播。
- 播放一轮后自动清屏（仅暗绿色背景）并结束程序。
"""
import os
import time
from typing import List, Tuple
from PIL import Image, ImageDraw, ImageFont

# 固定外观参数
SIZE = (640, 480)          # 画布大小
BG = "#0d2f1a"             # 暗绿色背景
FG = "#39ff14"             # 亮绿色文字
PADDING = 24               # 内边距
LINE_SPACING_RATIO = 0.25  # 行距比例
FULLWIDTH_SPACE = "\u3000" # 全角空格

# 每页停留秒数
PAGE_SECONDS = 1.5
# 清屏停留秒数
CLEAR_SECONDS = 1.0

# 常见中文字体候选路径
CJK_FONT_CANDIDATES = [
    os.environ.get("FAKE_AR_FONT", ""),  # 环境变量优先
    # Windows
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\msyhl.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
    r"C:\Windows\Fonts\simsun.ttc",
    # macOS
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/STHeiti Medium.ttc",
    "/System/Library/Fonts/Hiragino Sans GB W3.ttc",
    # Linux
    "/home/arglasses/iot/msyh.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJKsc-Regular.otf",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    "/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf",
    "/usr/share/fonts/opentype/adobe-source-han-sans/SourceHanSansCN-Regular.otf",
]

def _load_cjk_font(target_size: int) -> ImageFont.ImageFont:
    """加载中文字体"""
    for path in CJK_FONT_CANDIDATES:
        try:
            if path and os.path.exists(path):
                return ImageFont.truetype(path, target_size)
        except Exception:
            pass
    try:
        return ImageFont.truetype("arial.ttf", target_size)
    except Exception:
        return ImageFont.load_default()

def _pages_24(text: str) -> List[str]:
    """按 24 字分页，不足补全"""
    s = text.replace("\r", "").replace("\n", "")
    if not s:
        return [FULLWIDTH_SPACE * 24]
    pages = []
    n = (len(s) + 23) // 24
    for i in range(n):
        seg = s[i*24:(i+1)*24]
        if len(seg) < 24:
            seg += FULLWIDTH_SPACE * (24 - len(seg))
        pages.append(seg)
    return pages

def _split_3x8(seg24: str) -> List[str]:
    """切为三行，每行 8 字"""
    return [seg24[0:8], seg24[8:16], seg24[16:24]]

def _measure(draw: ImageDraw.ImageDraw, font: ImageFont.ImageFont, s: str) -> Tuple[int, int]:
    if hasattr(draw, "textbbox"):
        l, t, r, b = draw.textbbox((0, 0), s, font=font)
        return r - l, b - t
    else:
        return draw.textsize(s, font=font)

def _fit_font_size(lines: List[str], size: Tuple[int, int]) -> Tuple[ImageFont.ImageFont, int, int, int]:
    """找到最大可用字号"""
    W, H = size
    usable_w = W - 2 * PADDING
    usable_h = H - 2 * PADDING
    lo, hi = 10, 200
    best_font = None
    best_metrics = (0, 0, 0)

    dummy = Image.new("RGB", (10, 10), BG)
    d = ImageDraw.Draw(dummy)

    while lo <= hi:
        mid = (lo + hi) // 2
        font = _load_cjk_font(mid)
        _, line_h = _measure(d, font, "国")
        line_spacing_px = max(1, int(line_h * LINE_SPACING_RATIO))
        total_h = line_h * 3 + line_spacing_px * 2

        max_w = max(_measure(d, font, t)[0] for t in lines)

        if max_w <= usable_w and total_h <= usable_h:
            best_font = font
            best_metrics = (line_h, total_h, line_spacing_px)
            lo = mid + 1
        else:
            hi = mid - 1

    if best_font is None:
        best_font = _load_cjk_font(16)
        _, line_h = _measure(d, best_font, "国")
        line_spacing_px = max(1, int(line_h * LINE_SPACING_RATIO))
        total_h = line_h * 3 + line_spacing_px * 2
        best_metrics = (line_h, total_h, line_spacing_px)

    return best_font, best_metrics[0], best_metrics[1], best_metrics[2]

def _render_frame_from_seg(seg24: str) -> Image.Image:
    """渲染一页内容"""
    lines = _split_3x8(seg24)
    img = Image.new("RGB", SIZE, BG)
    draw = ImageDraw.Draw(img)
    font, line_h, total_h, line_spacing = _fit_font_size(lines, SIZE)
    W, H = SIZE
    y0 = (H - total_h) // 2

    for i, s in enumerate(lines):
        w, _ = _measure(draw, font, s)
        x = (W - w) // 2
        y = y0 + i * (line_h + line_spacing)
        draw.text((x, y), s, font=font, fill=FG, stroke_width=1, stroke_fill="#00330f")
    return img

def _save_overwrite(img: Image.Image, path: str):
    tmp = f"{path}.tmp"
    img.save(tmp, format="PNG", optimize=True)
    os.replace(tmp, path)

def fake_ar(text: str, output: str = "ar_frame.png", fps: int = 10):
    """
    三行×8字，分页播放一轮后清屏
    """
    interval = 1.0 / max(1, int(fps))
    frames_per_page = max(1, int(PAGE_SECONDS / interval))
    pages = _pages_24(text)

    # 播放一轮
    for seg in pages:
        img = _render_frame_from_seg(seg)
        for _ in range(frames_per_page):
            _save_overwrite(img, output)
            time.sleep(interval)

    # 清屏
    clear_img = Image.new("RGB", SIZE, BG)
    clear_frames = max(1, int(CLEAR_SECONDS / interval))
    for _ in range(clear_frames):
        _save_overwrite(clear_img, output)
        time.sleep(interval)

if __name__ == "__main__":
    demo = "欢迎使用AR模拟系统请按既定格式提供文本这是一段超过二十四字的内容用于分页演示"
    fake_ar(demo, output="ar_frame.png", fps=10)
