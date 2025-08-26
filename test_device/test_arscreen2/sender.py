#!/usr/bin/env python3
# -*- coding: gbk -*-  # 改为GBK编码声明
import serial
import time
import argparse
import os
from tqdm import tqdm
import subprocess  # 用于Linux权限处理

def send_file(serial_port: str, baud_rate: int, file_path: str):

    # 检查文件是否存在
    if not os.path.exists(file_path):
        print(f"错误: 文件未找到 -> {file_path}")
        return

    # 获取文件大小
    file_size = os.path.getsize(file_path)
    print(f"准备发送文件: {file_path} ({file_size} 字节)")

    ser = None
    try:
        # Linux特定: 检查串口权限
        if not os.access(serial_port, os.R_OK | os.W_OK):
            print(f"?? 权限不足: 尝试添加权限到 {serial_port}")
            try:
                subprocess.run(['sudo', 'chmod', '666', serial_port], check=True)
                print("权限已更新，请重新运行程序")
                return
            except Exception as e:
                print(f"? 权限修改失败: {e}")
                return

        # 1. 打开串口 (Linux设备路径)
        print(f"正在连接到 {serial_port} @ {baud_rate}...")
        ser = serial.Serial(
            port=serial_port,
            baudrate=baud_rate,
            timeout=5,
            # Linux特定: 设置标准串口参数[1,7](@ref)
            bytesize=serial.EIGHTBITS,
            parity=serial.PARITY_NONE,
            stopbits=serial.STOPBITS_ONE
        )
        
        # 等待ESP32重启并准备好
        time.sleep(2)

        # 2. 等待ESP32的就绪信号 ("ESP32_READY")
        print("等待ESP32就绪信号...")
        ready_signal = ser.readline().decode('utf-8', errors='ignore').strip()
        if ready_signal != "ESP32_READY":
            print(f"错误: 未收到预期的就绪信号，收到的是: '{ready_signal}'")
            print("? 尝试: 检查波特率设置或重启ESP32")
            return
        print("? ESP32已就绪！")

        # 3. 发送 "START" 指令
        print("发送START指令...")
        ser.write(b'START\n')

        # 4. 等待ESP32的确认 ("ACK_START")
        ack_signal = ser.readline().decode('utf-8', errors='ignore').strip()
        if ack_signal != "ACK_START":
            print(f"错误: 未收到START指令的确认，收到的是: '{ack_signal}'")
            print("? 尝试: 检查ESP32固件是否匹配")
            return
        print("? 收到确认，开始上传文件...")

        # 5. 读取并发送文件内容，并显示进度条
        with open(file_path, 'rb') as f:
            with tqdm(total=file_size, unit='B', unit_scale=True, desc="上传进度") as pbar:
                chunk_size = 1024  # 每次发送1KB
                while True:
                    chunk = f.read(chunk_size)
                    if not chunk:
                        break
                    ser.write(chunk)
                    pbar.update(len(chunk))
        
        print("\n? 文件上传完成。等待显示结果...")

        # 6. 等待ESP32的最终完成信号 ("DISPLAY_COMPLETE")
        done_signal = ser.readline().decode('utf-8', errors='ignore').strip()
        if done_signal == "DISPLAY_COMPLETE":
            print("? 成功！ESP32已确认显示完成。")
        else:
            print(f"?? 警告: 未收到最终确认信号，收到的是: '{done_signal}'")
            print("? 传输可能成功但确认丢失，请检查设备状态")

    except serial.SerialException as e:
        print(f"? 串口错误: {e}")
        print(f"? 尝试: 检查设备是否连接在 {serial_port} 或尝试其他波特率")
    except PermissionError:
        print(f"? 权限拒绝: 请尝试:")
        print(f"   1. 将用户加入dialout组: sudo usermod -aG dialout $USER")
        print(f"   2. 临时授权: sudo chmod 666 {serial_port}")
    except Exception as e:
        print(f"? 发生未知错误: {e}")
    finally:
        if ser and ser.is_open:
            ser.close()
            print("? 串口已关闭。")

def main(port: str = None, file: str = None, baud: int = 115200):
    """
    脚本主入口 (Linux优化版)
    """
    # 函数调用模式
    if port and file:
        print("?? 脚本通过函数调用方式运行...")
        send_file(port, baud, file)
    # 命令行工具模式
    else:
        print("? 脚本通过命令行方式运行...")
        parser = argparse.ArgumentParser(description="通过串口将.bin文件发送到ESP32显示屏 (Linux版)")
        parser.add_argument("port", type=str, help="串口号 (e.g., /dev/ttyUSB0, /dev/ttyACM0)")
        parser.add_argument("file", type=str, help="要发送的.bin文件路径")
        parser.add_argument("--baud", type=int, default=115200, help="波特率 (默认: 115200)")
        
        args = parser.parse_args()
        send_file(args.port, args.baud, args.file)

if __name__ == "__main__":
    # ===============================================================
    # Linux使用示例 (取消注释并修改参数)
    # ===============================================================
    #
    # 1. 定义参数 (Linux设备路径)
    # my_serial_port = "/dev/ttyUSB0"  # 常见USB转串口设备
    my_serial_port = "/dev/ttyACM0"  # 常见Arduino/ESP32设备
    my_file_path = "text.bin"       # 二进制文件路径
    my_baud_rate = 921600            # 波特率
    
    # 2. 直接调用
    main(port=my_serial_port, file=my_file_path, baud=my_baud_rate)
    #
    # ===============================================================
    
    # 或者使用命令行模式:
    # python3 sender.py /dev/ttyUSB0 image.bin --baud 115200
    main()