#!/usr/bin/env python3
# -*- coding: gbk -*-
import asyncio, json, websockets, pyaudio, os, traceback, cv2, numpy as np
import socket, sys, time, tempfile, shutil, signal, subprocess
# /usr/bin/python3 /home/arglasses/iot/pi_agent_copy.py
# ======== 配置 ========
AUDIO_HOST=os.getenv("AUDIO_HOST","127.0.0.1")
AUDIO_PORT=int(os.getenv("AUDIO_PORT",6006))
WS_URI=f"ws://{AUDIO_HOST}:{AUDIO_PORT}/ws"

# 音频输出设备（ALSA）。HifiBerry 通常是 hw:0,0。可用环境变量覆盖。
AUDIO_OUT_DEV = os.getenv("AUDIO_OUT_DEV", "plughw:0,0")

try:
    from fake_ar_cn import fake_ar
except ImportError:
    print("[Pi] Warning: fake_ar_cn module not found, AR functionality will be disabled")
    def fake_ar(*args, **kwargs):
        print("[Pi] fake_ar called but module not available")

CHUNK=1024; FORMAT=pyaudio.paInt16; CHANNELS=1; RATE=16000

# ======== 全局摄像头管理器 ========
class CameraManager:
    def __init__(self):
        self.cap = None
        self.cam_index = None
        self.is_initialized = False
        self.latest_frame = None
        self.frame_lock = asyncio.Lock()
        self.capture_task = None
        
    def _find_camera(self):
        print("[Pi] 正在检测物理摄像头设备...")
        for i in [0, 1]:
            device_path = f"/dev/video{i}"
            if not os.path.exists(device_path):
                print(f"[Pi] ? 设备 {device_path} 不存在")
                continue
            print(f"[Pi] 尝试打开 {device_path} ...")
            cap = cv2.VideoCapture(i)
            if not cap.isOpened():
                print(f"[Pi] ? 无法打开 {device_path}")
                cap.release()
                continue
            ret, frame = cap.read()
            if ret and frame is not None:
                print(f"[Pi] ? 成功读取图像帧：/dev/video{i}")
                cap.release()
                return i
            else:
                print(f"[Pi] ?? 打开了 {device_path}，但无法读取图像帧")
            cap.release()
        print("[Pi] ? 没有找到可用的物理摄像头")
        return None
        
    async def initialize(self):
        if self.is_initialized:
            return True
            
        self.cam_index = self._find_camera()
        if self.cam_index is None:
            print("[Pi] 摄像头初始化失败：未找到可用设备")
            return False
            
        self.cap = cv2.VideoCapture(self.cam_index)
        if not self.cap.isOpened():
            print(f"[Pi] 摄像头初始化失败：无法打开 /dev/video{self.cam_index}")
            return False
            
        # 设置摄像头参数
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        self.cap.set(cv2.CAP_PROP_FPS, 15)
        self.cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, 0.75)
        self.cap.set(cv2.CAP_PROP_EXPOSURE, -5)
        self.cap.set(cv2.CAP_PROP_GAIN, 10)
        self.cap.set(cv2.CAP_PROP_BRIGHTNESS, 0.6)
        self.cap.set(cv2.CAP_PROP_CONTRAST, 1.0)
        self.cap.set(cv2.CAP_PROP_AUTO_WB, 1)
        
        # 强制启用自动对焦功能
        print("[Pi] 启用自动对焦功能...")
        autofocus_result = self.cap.set(cv2.CAP_PROP_AUTOFOCUS, 1)
        print(f"[Pi] 自动对焦设置结果: {autofocus_result}")
        
        # 尝试设置对焦模式为连续自动对焦
        try:
            self.cap.set(cv2.CAP_PROP_FOCUS_AUTO, 1)  # 连续自动对焦
            print("[Pi] 连续自动对焦已启用")
        except:
            print("[Pi] 连续自动对焦设置失败，使用默认自动对焦")
        
        # 验证自动对焦是否启用
        autofocus_status = self.cap.get(cv2.CAP_PROP_AUTOFOCUS)
        print(f"[Pi] 当前自动对焦状态: {autofocus_status}")
        
        # 等待摄像头稳定和自动对焦
        print("[Pi] 摄像头初始化中，等待自动对焦稳定...")
        await asyncio.sleep(5.0)  # 增加等待时间到5秒
        print("[Pi] 自动对焦稳定完成")
        
        # 启动持续捕获任务
        self.capture_task = asyncio.create_task(self._continuous_capture())
        self.is_initialized = True
        print("[Pi] 摄像头初始化完成，开始持续捕获")
        return True
        
    async def _continuous_capture(self):
        """持续捕获帧的后台任务"""
        frame_count = 0
        while True:
            try:
                if self.cap and self.cap.isOpened():
                    ret, frame = self.cap.read()
                    if ret and frame is not None:
                        async with self.frame_lock:
                            self.latest_frame = frame.copy()
                    
                    # 每300帧（约10秒）重新触发一次自动对焦
                    frame_count += 1
                    if frame_count % 30 == 0:
                        try:
                            # 重新触发自动对焦
                            self.cap.set(cv2.CAP_PROP_AUTOFOCUS, 0)
                            await asyncio.sleep(0.1)
                            self.cap.set(cv2.CAP_PROP_AUTOFOCUS, 1)
                            print("[Pi] 重新触发自动对焦")
                        except Exception as af_e:
                            print(f"[Pi] 自动对焦触发失败: {af_e}")
                            
                await asyncio.sleep(0.033)  # 约30fps
            except Exception as e:
                print(f"[Pi] 持续捕获错误: {e}")
                await asyncio.sleep(1)
                
    async def capture_frame(self, quality=90):
        """捕获当前最新帧"""
        if not self.is_initialized:
            success = await self.initialize()
            if not success:
                raise RuntimeError("摄像头初始化失败")
            
        async with self.frame_lock:
            if self.latest_frame is None:
                raise RuntimeError("没有可用的图像帧")
            frame = self.latest_frame.copy()
            
        # 编码为JPEG
        ok, buf = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), quality])
        if not ok:
            raise RuntimeError("图像编码失败")
        return buf.tobytes()
        
    async def capture_best_frame(self, num_frames=5, quality=90):
        """捕获多帧选择最清晰的"""
        if not self.is_initialized:
            success = await self.initialize()
            if not success:
                raise RuntimeError("摄像头初始化失败")
        
        # 在拍摄前重新触发自动对焦以确保最佳效果
        print("[Pi] 拍摄前重新触发自动对焦...")
        try:
            self.cap.set(cv2.CAP_PROP_AUTOFOCUS, 0)
            await asyncio.sleep(0.2)
            self.cap.set(cv2.CAP_PROP_AUTOFOCUS, 1)
            await asyncio.sleep(2.0)  # 等待自动对焦完成
            print("[Pi] 自动对焦重新触发完成")
        except Exception as e:
            print(f"[Pi] 自动对焦重新触发失败: {e}")
            
        best_frame = None
        best_clarity = 0
        
        for i in range(num_frames):
            async with self.frame_lock:
                if self.latest_frame is None:
                    continue
                frame = self.latest_frame.copy()
                
            # 计算清晰度
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            clarity = cv2.Laplacian(gray, cv2.CV_64F).var()
            print(f"[Pi] 帧 {i+1}/{num_frames}, 清晰度: {clarity:.1f}")
            
            if clarity > best_clarity:
                best_clarity = clarity
                best_frame = frame.copy()
                
            # 如果清晰度很高，提前结束
            if clarity > 200:
                print(f"[Pi] 清晰度达标，提前结束")
                break
                
            await asyncio.sleep(0.2)
            
        if best_frame is None:
            raise RuntimeError("无法获取有效图像帧")
            
        print(f"[Pi] 选择最清晰帧，清晰度: {best_clarity:.1f}")
        
        # 编码为JPEG
        ok, buf = cv2.imencode(".jpg", best_frame, [int(cv2.IMWRITE_JPEG_QUALITY), quality])
        if not ok:
            raise RuntimeError("图像编码失败")
        return buf.tobytes()
        
    def start(self):
        """启动摄像头管理器（同步方法）"""
        # 这里只是标记需要初始化，实际初始化在第一次使用时进行
        print("[Pi] 摄像头管理器已标记启动")
        
    def stop(self):
        """停止摄像头管理器"""
        if self.capture_task:
            self.capture_task.cancel()
        if self.cap:
            self.cap.release()
        self.is_initialized = False
        print("[Pi] 摄像头管理器已停止")
        
    def cleanup(self):
        """清理资源（别名方法）"""
        self.stop()

# 全局摄像头管理器实例
camera_manager = CameraManager()

# ======== 可选的 AR 动画（保留你原来的） ========
async def async_ar(text):
    from ar import ar
    import asyncio
    loop = asyncio.get_running_loop()
    await loop.run_in_executor(None, ar, text)

async def async_fake_ar(text,output="ar_frame.png", fps=10):
    import asyncio
    from fake_ar_cn import fake_ar
    loop = asyncio.get_running_loop()
    await loop.run_in_executor(None, fake_ar, text, output, fps)

# ======== 工具：等待隧道 ========
def wait_tunnel(port=6006, timeout=10):
    t0=time.time()
    while time.time()-t0 < timeout:
        s=socket.socket(); ok=s.connect_ex(("127.0.0.1", port)); s.close()
        if ok==0: return
        time.sleep(1)
    sys.exit(f"[Pi] ? 本地端口 {port} 未监听，SSH 隧道未启动")

wait_tunnel()

# =========================================
# 新增：自动播放 MP3 （优先 mpg123；回退 ffmpeg->aplay）
# =========================================
_player_proc = None  # 全局播放进程，保证只播一个

def _which(cmd: str) -> str | None:
    return shutil.which(cmd)

async def _kill_prev_player():
    global _player_proc
    if _player_proc and _player_proc.returncode is None:
        try:
            _player_proc.send_signal(signal.SIGTERM)
            try:
                await asyncio.wait_for(_player_proc.wait(), timeout=2.0)
            except asyncio.TimeoutError:
                _player_proc.kill()
        except ProcessLookupError:
            pass
    _player_proc = None

# 记得在 import 区域加一行：  import shlex
import shlex
async def play_mp3_auto(path: str,
                        alsa_dev: str = AUDIO_OUT_DEV,
                        volume: str = "1"):
    """
    用 shell 管道播放 MP3：
       ffmpeg … -f wav - | aplay …
    """
    global _player_proc
    await _kill_prev_player()

    # 基础依赖是否存在
    if not (_which("ffmpeg") and _which("aplay")):
        print("[Pi] ? 请先安装 ffmpeg 和 alsa-utils")
        return

    # 构造与手动一致的命令
    cmd = (
        f'ffmpeg -v error -i {shlex.quote(path)} '
        f'-af "volume={volume}" -f wav - | '
        f'aplay -q -D {shlex.quote(alsa_dev)}'
    )

    try:
        _player_proc = await asyncio.create_subprocess_shell(
            cmd,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL
        )
        print(f"[Pi] ? {cmd}")
        await _player_proc.wait()
        print("[Pi] ? 播放结束")
    except Exception as e:
        print("[Pi] 播放失败：", e)

# =========================================

# ---------- 音频上行（原样保留） ----------
async def send_audio(ws):
    pa=pyaudio.PyAudio()
    st=pa.open(format=FORMAT,channels=CHANNELS,rate=RATE,
               input=True,frames_per_buffer=CHUNK)
    print("[Pi] ? start audio")
    try:
        while True:
            await ws.send(st.read(CHUNK,exception_on_overflow=False))
            await asyncio.sleep(0)
    except Exception as e:
        print("[Pi] audio err",e); traceback.print_exc()
    finally:
        st.stop_stream(); st.close(); pa.terminate()

# ---------- 摄像（原样保留） ----------
# 旧的摄像头检测函数已移至CameraManager类中

# 旧的拍照函数已替换为使用CameraManager

async def take_a_photo(ws):
    try:
        img = await camera_manager.capture_best_frame(num_frames=5, quality=90)
        await ws.send(json.dumps({"tag":"photo","payload_hex":img.hex()}))
        print("[Pi] ? photo sent",len(img))
    except Exception as e:
        print("[Pi] photo err",e)

# 旧的快速拍照函数已替换为使用CameraManager

async def periodic_detection(ws):
    """定时检测协程，每2秒拍照并发送到服务器进行多目标检测"""
    print("[Pi] 启动定时检测功能...")
    while True:
        try:
            await asyncio.sleep(2)  # 2秒间隔
            img = await camera_manager.capture_frame(quality=80)  # 快速捕获当前帧
            await ws.send(json.dumps({
                "tag": "periodic_detection",
                "payload_hex": img.hex()
            }))
            # print("[Pi] 定时检测照片已发送", len(img))  # 减少日志输出
        except Exception as e:
            print(f"[Pi] 定时检测错误: {e}")
            await asyncio.sleep(5)  # 错误时等待更长时间再重试

# ======== 视频流协程（原样保留） ========
async def _video_loop(ws, fps=10):
    cam_index = _find_camera()
    if cam_index is None:
        print("[Pi] 视频流错误: 未找到可用摄像头设备")
        return
    cap = cv2.VideoCapture(cam_index)
    if not cap.isOpened():
        print(f"[Pi] 视频流错误: 无法打开摄像头 /dev/video{cam_index}")
        return
    try:
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        cap.set(cv2.CAP_PROP_FPS, fps)
        cap.set(cv2.CAP_PROP_AUTOFOCUS, 1)
        cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, 1)

        interval = 1.0/fps
        consecutive_failures = 0
        max_failures = 10

        while True:
            ok, frm = cap.read()
            if not ok:
                consecutive_failures += 1
                if consecutive_failures >= max_failures:
                    print(f"[Pi] 视频流错误: 连续{max_failures}次读取失败，停止视频流")
                    break
                await asyncio.sleep(0.1)
                continue
            consecutive_failures = 0
            ok, buf = cv2.imencode(".jpg", frm, [int(cv2.IMWRITE_JPEG_QUALITY), 85])
            if not ok:
                continue
            try:
                await ws.send(json.dumps({"tag": "video_frame",
                                         "payload_hex": buf.tobytes().hex()}))
            except Exception as e:
                print(f"[Pi] 视频流发送错误: {e}")
                break
            await asyncio.sleep(interval)
    except Exception as e:
        print(f"[Pi] 视频流异常: {e}")
    finally:
        cap.release()
        print("[Pi] 视频流已停止")

video_task=None  # 全局任务引用

# ======== 接收命令（这里接入自动播放） ========
async def recv_cmd(ws):
    global video_task

    async for msg in ws:
        data = json.loads(msg)

        # 统一处理 text+audio response
        if data.get("tag") == "response":
            fn = data["filename"]
            question = data.get("question", "")
            answer   = data.get("text", "")
            # 保存问答到同一 txt
            txt_fn = f"response_{fn}.txt"
            with open(txt_fn, "w", encoding="utf-8") as f:
                f.write(f"Q: {question}\nA: {answer}")
            print(f"[Pi] ? Saved Q&A: {txt_fn}")

            # 保存音频
            mp3_fn = f"response_{fn}.mp3"
            mp3_bytes = bytes.fromhex(data.get("payload_hex", ""))
            with open(mp3_fn, "wb") as f:
                f.write(mp3_bytes)
            print(f"[Pi] ? Saved audio: {mp3_fn}")

            # 播放 MP3（异步，不阻塞主循环）
            asyncio.create_task(play_mp3_auto(mp3_fn))

            # 可选：同时做个 AR 文本动画（保持你原逻辑）
            asyncio.create_task(async_fake_ar(answer))
            continue

        # 原有命令处理（拍照/视频）
        cmd = data.get("cmd")
        if cmd == "photo":
            asyncio.create_task(take_a_photo(ws))
        elif cmd == "video_start" and video_task is None:
            video_task = asyncio.create_task(_video_loop(ws))
            print("[Pi] ?? start streaming")
        elif cmd == "video_stop" and video_task:
            video_task.cancel()
            video_task = None
            print("[Pi] ?? stop streaming")
        else:
            print("[Pi] 未知消息:", data)

# ---------- 主循环 ----------
async def main():
    while True:
        try:
            print("[Pi] ? connect",WS_URI)
            async with websockets.connect(WS_URI,ping_interval=20) as ws:
                await asyncio.gather(send_audio(ws), recv_cmd(ws), periodic_detection(ws))
        except Exception as e:
            print("[Pi] reconnect in 5s",e); await asyncio.sleep(5)

if __name__=="__main__":
    # ---------- 初始化摄像头管理器 ----------
    print("[Pi] 启动摄像头管理器...")
    try:
        camera_manager.start()
        print("[Pi] ? 摄像头管理器启动成功")
    except Exception as e:
        print(f"[Pi] ? 摄像头管理器启动失败: {e}")
        print("[Pi] 拍照和视频功能将不可用")

    try:
        asyncio.run(main())
    finally:
        # 程序退出时清理摄像头资源
        camera_manager.stop()
