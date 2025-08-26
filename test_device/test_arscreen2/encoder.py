#!/usr/bin/env python3
# -*- coding: gbk -*-
import sys
from PIL import Image, ImageDraw, ImageFont
import argparse

# 显示屏的分辨率
SCREEN_WIDTH = 640
SCREEN_HEIGHT = 480

def image_to_pixel_data(img: Image.Image) -> bytearray:
    """
    将Pillow图像对象转换为目标设备的4位灰度像素数据。
    """
    # 1. 确保图像是640x480分辨率和8位灰度模式
    if img.size != (SCREEN_WIDTH, SCREEN_HEIGHT):
        print(f"警告: 图像尺寸不是 {SCREEN_WIDTH}x{SCREEN_HEIGHT}，将自动缩放。")
        img = img.resize((SCREEN_WIDTH, SCREEN_HEIGHT), Image.Resampling.LANCZOS)
    
    if img.mode != 'L':
        img = img.convert('L') # 转换为8位灰度图
    
    img = img.transpose(Image.FLIP_LEFT_RIGHT) #文字镜像翻转

    print("图像已转换为640x480的8位灰度图。")

    # 2. 获取像素数据并转换为4位灰度并打包
    pixels = list(img.getdata())
    packed_data = bytearray()
    
    print("开始打包像素数据...")
    for i in range(0, len(pixels), 2):
        # 获取相邻的两个8位灰度像素 (0-255)
        p1_8bit = pixels[i]
        p2_8bit = pixels[i+1]
        
        # 将8位灰度值转换为4位 (0-15)
        p1_4bit = p1_8bit // 16
        p2_4bit = p2_8bit // 16
        
        # 将两个4位像素打包成一个字节
        # 格式: (第一个像素 << 4) | 第二个像素
        packed_byte = (p1_4bit << 4) | p2_4bit
        packed_data.append(packed_byte)
        
    print(f"打包完成。总字节数: {len(packed_data)}")
    return packed_data

def text_to_pixel_data(text: str, font_path: str, font_size: int) -> bytearray:
    """
    将文字渲染成图像，然后转换为像素数据。
    """
    print(f"正在渲染文字: '{text}'")
    # 1. 创建一个640x480的黑色背景图像
    img = Image.new('1', (SCREEN_WIDTH, SCREEN_HEIGHT), 0)
    draw = ImageDraw.Draw(img)

    # 2. 加载字体
    try:
        font = ImageFont.truetype(font_path, font_size)
    except IOError:
        print(f"错误: 无法找到或加载字体文件: {font_path}")
        sys.exit(1)

    # 3. 在图像上绘制文字（白色）
    # anchor='mm'表示文本的中心点在指定坐标
    position = (SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2)
    draw.text(position, text, font=font, fill=1, anchor='mm')
    
    print("文字渲染为图像完成。")
    
    # 4. 调用图像转换函数处理这张新生成的图像
    return image_to_pixel_data(img)

def main():
    parser = argparse.ArgumentParser(description="将图像或文字转换为JBD013VGA的4位灰度像素编码。")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # "image" 子命令
    parser_image = subparsers.add_parser("image", help="转换一个图像文件。")
    parser_image.add_argument("input_path", type=str, help="输入图像文件的路径 (e.g., my_photo.jpg)。")
    parser_image.add_argument("output_path", type=str, help="输出的二进制像素数据文件路径 (e.g., output.bin)。")

    # "text" 子命令
    parser_text = subparsers.add_parser("text", help="转换一段文字。")
    parser_text.add_argument("text_to_render", type=str, help="要显示的文字字符串。")
    parser_text.add_argument("output_path", type=str, help="输出的二进制像素数据文件路径 (e.g., text_output.bin)。")
    parser_text.add_argument("--font_path", type=str, default="msyh.ttc", help="字体文件的路径 (e.g., C:/Windows/Fonts/msyh.ttc)。默认为 'msyh.ttc'。")
    parser_text.add_argument("--font_size", type=int, default=48, help="字体大小。默认为 48。")

    args = parser.parse_args()

    pixel_data = None
    if args.command == "image":
        try:
            img = Image.open(args.input_path)
            pixel_data = image_to_pixel_data(img)
        except FileNotFoundError:
            print(f"错误: 输入文件未找到: {args.input_path}")
            sys.exit(1)
    
    elif args.command == "text":
        pixel_data = text_to_pixel_data(args.text_to_render, args.font_path, args.font_size)

    if pixel_data:
        # 将打包好的字节数据写入二进制文件
        with open(args.output_path, 'wb') as f:
            f.write(pixel_data)
        print(f"成功！像素数据已写入到: {args.output_path}")

if __name__ == "__main__":
    main()
