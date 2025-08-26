#!/usr/bin/env python3
# -*- coding: gbk -*-
import numpy as np
import wave, subprocess, os, tempfile, sys

# ===== 可改参数 =====
CARD_DEV = "hw:0,0"     # HifiBerry DAC 通常是 card 0, device 0
DURATION = 1.0          # 秒
FREQ = 1000             # Hz
VOLUME = 0.5            # 0.0~1.0
SAMPLE_RATE = 44100     # 采样率
# ====================

def gen_tone_stereo(freq=1000, duration=1.0, sr=44100, volume=0.5):
    t = np.linspace(0, duration, int(sr*duration), endpoint=False, dtype=np.float32)
    tone = (np.sin(2*np.pi*freq*t) * volume).astype(np.float32)
    # 双声道相同
    stereo = np.stack([tone, tone], axis=1)
    # 转 16-bit PCM
    pcm16 = np.int16(np.clip(stereo, -1.0, 1.0) * 32767)
    return pcm16.tobytes()

def write_wav(path, pcm_bytes, sr=44100, nch=2, sampwidth=2):
    with wave.open(path, 'wb') as wf:
        wf.setnchannels(nch)
        wf.setsampwidth(sampwidth)  # 16-bit
        wf.setframerate(sr)
        wf.writeframes(pcm_bytes)

def play_with_aplay(wav_path, device="hw:0,0"):
    try:
        subprocess.run(
            ["aplay", "-D", device, wav_path],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT
        )
        return True
    except subprocess.CalledProcessError:
        return False
    except FileNotFoundError:
        print("未找到 aplay，请先安装 alsa-utils：sudo apt-get install -y alsa-utils")
        return False

def main():
    pcm = gen_tone_stereo(FREQ, DURATION, SAMPLE_RATE, VOLUME)
    # 用临时文件，退出即删除
    with tempfile.TemporaryDirectory() as td:
        wav_path = os.path.join(td, "test_tone.wav")
        write_wav(wav_path, pcm, SAMPLE_RATE, 2, 2)
        print(f"播放 1kHz 测试音（{DURATION}s）-> 设备 {CARD_DEV}")
        ok1 = play_with_aplay(wav_path, CARD_DEV)
        ok2 = play_with_aplay(wav_path, CARD_DEV)
        if ok1 and ok2:
            print("? 播放成功（左右声道/两次）。如果没听到，请检查音量与接线。")
            sys.exit(0)
        else:
            print("? 播放失败。请检查：1) 设备号是否为 hw:0,0；2) 扬声器/功放接线；3) 音量与静音状态；4) alsamixer。")
            sys.exit(1)

if __name__ == "__main__":
    main()
