# -*- coding: gbk -*-
import cv2
import time

def get_available_camera():
    for i in range(10):
        cap = cv2.VideoCapture(i)
        if cap.isOpened():
            print(f"[?] 摄像头 /dev/video{i} 可用")
            cap.release()
            return i
        else:
            print(f"[?] 摄像头 /dev/video{i} 无法打开")
    return None

def take_photo(index):
    cap = cv2.VideoCapture(index)
    if not cap.isOpened():
        print("? 无法打开摄像头")
        return
    time.sleep(2)  # 等待摄像头稳定
    ret, frame = cap.read()
    if ret:
        cv2.imwrite("test_photo.jpg", frame)
        print("? 拍照成功，已保存为 test_photo.jpg")
    else:
        print("? 拍照失败，无法读取图像")
    cap.release()

if __name__ == "__main__":
    cam_index = get_available_camera()
    if cam_index is not None:
        take_photo(cam_index)
    else:
        print("? 未找到可用摄像头")
