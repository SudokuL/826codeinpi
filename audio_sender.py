#!/usr/bin/env python3

import socket
import pyaudio
import signal
import sys

SERVER_HOST = "127.0.0.1"
SERVER_PORT = 6006

CHUNK = 1024
FORMAT = pyaudio.paInt16
CHANNELS = 1
RATE = 16000

running = True
def stop(sig, frame):
    global running
    running = False
signal.signal(signal.SIGINT, stop)

pa = pyaudio.PyAudio()
stream = pa.open(format=FORMAT, channels=CHANNELS, rate=RATE,
                 input=True, frames_per_buffer=CHUNK)

sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)

sock.connect((SERVER_HOST, SERVER_PORT))
print("[INFO] Connected, start streaming")

try:
    while running:
        data = stream.read(CHUNK, exception_on_overflow=False)
        sock.sendall(data)
except Exception as e:
    print(f"[ERR] {e}")
finally:
    stream.stop_stream()
    stream.close()
    pa.terminate()
    sock.close()
    print("[INFO] Streaming stopped")
