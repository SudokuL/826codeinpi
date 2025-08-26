#!/usr/bin/env python3
# -*- coding: gbk -*-
"""
高级对焦优化器
专门针对自动对焦效果不佳的摄像头设计的优化方案
"""

import cv2
import numpy as np
import time
import os
import sys
import json
from datetime import datetime

class AdvancedFocusOptimizer:
    def __init__(self):
        self.cap = None
        self.focus_history = []
        self.best_settings = {}
        
    def init_camera(self, camera_id=0):
        """初始化摄像头"""
        print(f"正在初始化摄像头 {camera_id}...")
        
        try:
            self.cap = cv2.VideoCapture(camera_id)
            
            if not self.cap.isOpened():
                print(f"错误: 无法打开摄像头 {camera_id}")
                return False
            
            # 设置高分辨率以获得更好的对焦效果
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1920)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 1080)
            self.cap.set(cv2.CAP_PROP_FPS, 30)
            
            # 获取实际参数
            width = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            height = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            fps = self.cap.get(cv2.CAP_PROP_FPS)
            
            print(f"摄像头初始化成功!")
            print(f"分辨率: {width}x{height}")
            print(f"帧率: {fps:.1f} FPS")
            
            # 预热摄像头
            for i in range(15):
                ret, frame = self.cap.read()
                if not ret:
                    print("警告: 摄像头读取失败")
                    return False
                time.sleep(0.1)
            
            print("摄像头准备就绪!")
            return True
            
        except Exception as e:
            print(f"摄像头初始化失败: {e}")
            return False
    
    def calculate_sharpness_advanced(self, image):
        """高级清晰度计算 - 多种算法组合"""
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        
        # 1. 拉普拉斯方差
        laplacian = cv2.Laplacian(gray, cv2.CV_64F)
        lap_var = laplacian.var()
        
        # 2. Sobel梯度
        sobelx = cv2.Sobel(gray, cv2.CV_64F, 1, 0, ksize=3)
        sobely = cv2.Sobel(gray, cv2.CV_64F, 0, 1, ksize=3)
        sobel_mean = np.sqrt(sobelx**2 + sobely**2).mean()
        
        # 3. 方差
        variance = gray.var()
        
        # 4. Brenner梯度
        brenner = np.sum((gray[:-2, :] - gray[2:, :])**2)
        
        # 5. Tenengrad梯度
        gx = cv2.Sobel(gray, cv2.CV_64F, 1, 0, ksize=3)
        gy = cv2.Sobel(gray, cv2.CV_64F, 0, 1, ksize=3)
        tenengrad = np.sum(gx**2 + gy**2)
        
        # 6. 高频成分
        f_transform = np.fft.fft2(gray)
        f_shift = np.fft.fftshift(f_transform)
        magnitude_spectrum = np.abs(f_shift)
        high_freq = np.sum(magnitude_spectrum[gray.shape[0]//4:3*gray.shape[0]//4, 
                                           gray.shape[1]//4:3*gray.shape[1]//4])
        
        # 综合评分 (加权平均)
        weights = [0.25, 0.20, 0.15, 0.15, 0.15, 0.10]
        scores = [lap_var, sobel_mean, variance/1000, brenner/1000000, 
                 tenengrad/1000000, high_freq/1000000]
        
        composite_score = sum(w * s for w, s in zip(weights, scores))
        
        return {
            'composite': composite_score,
            'laplacian': lap_var,
            'sobel': sobel_mean,
            'variance': variance,
            'brenner': brenner,
            'tenengrad': tenengrad,
            'high_freq': high_freq
        }
    
    def optimize_camera_settings(self):
        """优化摄像头设置以提高对焦效果"""
        print("\n=== 优化摄像头设置 ===")
        
        best_score = 0
        best_settings = {}
        
        # 测试不同的设置组合
        settings_to_test = [
            # (曝光, 亮度, 对比度, 饱和度)
            (-6, 0.5, 1.2, 50),
            (-4, 0.6, 1.3, 55),
            (-2, 0.7, 1.4, 60),
            (0, 0.8, 1.5, 65),
            (2, 0.9, 1.6, 70),
            (-8, 0.4, 1.1, 45),
            (-10, 0.3, 1.0, 40),
        ]
        
        for i, (exp, bright, contrast, sat) in enumerate(settings_to_test):
            print(f"\n测试设置组合 {i+1}/{len(settings_to_test)}")
            print(f"曝光: {exp}, 亮度: {bright}, 对比度: {contrast}, 饱和度: {sat}")
            
            try:
                # 应用设置
                self.cap.set(cv2.CAP_PROP_EXPOSURE, exp)
                self.cap.set(cv2.CAP_PROP_BRIGHTNESS, bright)
                self.cap.set(cv2.CAP_PROP_CONTRAST, contrast)
                self.cap.set(cv2.CAP_PROP_SATURATION, sat)
                
                time.sleep(1.5)  # 等待设置生效
                
                # 拍照测试
                ret, frame = self.cap.read()
                if ret:
                    scores = self.calculate_sharpness_advanced(frame)
                    composite_score = scores['composite']
                    
                    print(f"综合清晰度得分: {composite_score:.2f}")
                    
                    if composite_score > best_score:
                        best_score = composite_score
                        best_settings = {
                            'exposure': exp,
                            'brightness': bright,
                            'contrast': contrast,
                            'saturation': sat,
                            'score': composite_score
                        }
                        cv2.imwrite(f"optimized_settings_best.jpg", frame)
                        
            except Exception as e:
                print(f"设置测试失败: {e}")
        
        print(f"\n最佳设置组合:")
        print(f"曝光: {best_settings.get('exposure', 'N/A')}")
        print(f"亮度: {best_settings.get('brightness', 'N/A')}")
        print(f"对比度: {best_settings.get('contrast', 'N/A')}")
        print(f"饱和度: {best_settings.get('saturation', 'N/A')}")
        print(f"最佳得分: {best_settings.get('score', 0):.2f}")
        
        self.best_settings = best_settings
        return best_settings
    
    def fine_tune_manual_focus(self):
        """精细调节手动对焦"""
        print("\n=== 精细手动对焦调节 ===")
        
        # 应用最佳设置
        if self.best_settings:
            try:
                self.cap.set(cv2.CAP_PROP_EXPOSURE, self.best_settings['exposure'])
                self.cap.set(cv2.CAP_PROP_BRIGHTNESS, self.best_settings['brightness'])
                self.cap.set(cv2.CAP_PROP_CONTRAST, self.best_settings['contrast'])
                self.cap.set(cv2.CAP_PROP_SATURATION, self.best_settings['saturation'])
                time.sleep(1)
                print("已应用最佳摄像头设置")
            except:
                print("无法应用最佳设置，使用默认设置")
        
        # 关闭自动对焦
        try:
            self.cap.set(cv2.CAP_PROP_AUTOFOCUS, 0)
            time.sleep(0.5)
            print("已关闭自动对焦")
        except:
            print("无法关闭自动对焦")
        
        best_focus = 0
        best_score = 0
        focus_data = []
        
        # 粗调: 大步长扫描
        print("\n第一阶段: 粗调扫描 (步长: 25)")
        coarse_range = list(range(0, 256, 25))
        
        for focus_val in coarse_range:
            try:
                self.cap.set(cv2.CAP_PROP_FOCUS, focus_val)
                time.sleep(0.8)
                
                ret, frame = self.cap.read()
                if ret:
                    scores = self.calculate_sharpness_advanced(frame)
                    composite_score = scores['composite']
                    focus_data.append((focus_val, composite_score))
                    
                    print(f"焦距: {focus_val:3d}, 得分: {composite_score:8.2f}")
                    
                    if composite_score > best_score:
                        best_score = composite_score
                        best_focus = focus_val
                        
            except Exception as e:
                print(f"焦距 {focus_val} 测试失败: {e}")
        
        # 细调: 在最佳点附近小步长扫描
        print(f"\n第二阶段: 细调扫描 (最佳粗调焦距: {best_focus})")
        fine_start = max(0, best_focus - 25)
        fine_end = min(255, best_focus + 25)
        fine_range = list(range(fine_start, fine_end + 1, 5))
        
        for focus_val in fine_range:
            try:
                self.cap.set(cv2.CAP_PROP_FOCUS, focus_val)
                time.sleep(1.0)  # 细调时等待更长时间
                
                ret, frame = self.cap.read()
                if ret:
                    scores = self.calculate_sharpness_advanced(frame)
                    composite_score = scores['composite']
                    focus_data.append((focus_val, composite_score))
                    
                    print(f"焦距: {focus_val:3d}, 得分: {composite_score:8.2f}")
                    
                    if composite_score > best_score:
                        best_score = composite_score
                        best_focus = focus_val
                        cv2.imwrite("manual_focus_best_fine.jpg", frame)
                        
            except Exception as e:
                print(f"焦距 {focus_val} 细调失败: {e}")
        
        print(f"\n最终最佳焦距: {best_focus}")
        print(f"最终最佳得分: {best_score:.2f}")
        
        return best_focus, best_score, focus_data
    
    def test_roi_focus(self):
        """测试感兴趣区域(ROI)对焦"""
        print("\n=== ROI区域对焦测试 ===")
        
        ret, frame = self.cap.read()
        if not ret:
            print("无法获取图像")
            return None
        
        h, w = frame.shape[:2]
        
        # 定义不同的ROI区域
        roi_regions = {
            'center': (w//4, h//4, w//2, h//2),
            'top_left': (0, 0, w//2, h//2),
            'top_right': (w//2, 0, w//2, h//2),
            'bottom_left': (0, h//2, w//2, h//2),
            'bottom_right': (w//2, h//2, w//2, h//2),
            'center_small': (3*w//8, 3*h//8, w//4, h//4)
        }
        
        roi_scores = {}
        
        for roi_name, (x, y, roi_w, roi_h) in roi_regions.items():
            roi = frame[y:y+roi_h, x:x+roi_w]
            if roi.size > 0:
                scores = self.calculate_sharpness_advanced(roi)
                roi_scores[roi_name] = scores['composite']
                print(f"ROI {roi_name:12s}: {scores['composite']:8.2f}")
                
                # 保存ROI图像
                cv2.imwrite(f"roi_{roi_name}.jpg", roi)
        
        # 找到最佳ROI
        best_roi = max(roi_scores, key=roi_scores.get)
        print(f"\n最佳ROI区域: {best_roi} (得分: {roi_scores[best_roi]:.2f})")
        
        return roi_scores
    
    def adaptive_focus_search(self):
        """自适应对焦搜索算法"""
        print("\n=== 自适应对焦搜索 ===")
        
        # 关闭自动对焦
        try:
            self.cap.set(cv2.CAP_PROP_AUTOFOCUS, 0)
            time.sleep(0.5)
        except:
            pass
        
        # 三分搜索算法
        left, right = 0, 255
        tolerance = 2
        
        def get_focus_score(focus_val):
            try:
                self.cap.set(cv2.CAP_PROP_FOCUS, focus_val)
                time.sleep(1.0)
                ret, frame = self.cap.read()
                if ret:
                    scores = self.calculate_sharpness_advanced(frame)
                    return scores['composite']
            except:
                pass
            return 0
        
        print("使用三分搜索算法寻找最佳焦距...")
        
        iteration = 0
        while right - left > tolerance and iteration < 10:
            iteration += 1
            
            # 三分点
            m1 = left + (right - left) // 3
            m2 = right - (right - left) // 3
            
            score1 = get_focus_score(m1)
            score2 = get_focus_score(m2)
            
            print(f"迭代 {iteration}: 范围[{left}, {right}], 测试点 {m1}({score1:.2f}) vs {m2}({score2:.2f})")
            
            if score1 > score2:
                right = m2
            else:
                left = m1
        
        optimal_focus = (left + right) // 2
        final_score = get_focus_score(optimal_focus)
        
        print(f"\n自适应搜索结果:")
        print(f"最佳焦距: {optimal_focus}")
        print(f"最佳得分: {final_score:.2f}")
        
        # 保存最佳结果
        try:
            self.cap.set(cv2.CAP_PROP_FOCUS, optimal_focus)
            time.sleep(1.0)
            ret, frame = self.cap.read()
            if ret:
                cv2.imwrite("adaptive_focus_best.jpg", frame)
        except:
            pass
        
        return optimal_focus, final_score
    
    def generate_focus_report(self):
        """生成对焦优化报告"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_file = f"focus_optimization_report_{timestamp}.json"
        
        report = {
            'timestamp': timestamp,
            'camera_settings': self.best_settings,
            'focus_history': self.focus_history,
            'recommendations': []
        }
        
        # 添加建议
        if self.best_settings.get('score', 0) > 20:
            report['recommendations'].append("摄像头设置优化效果良好")
        else:
            report['recommendations'].append("建议检查摄像头硬件或环境光线")
        
        report['recommendations'].extend([
            "使用手动对焦模式以获得更稳定的效果",
            "确保拍摄对象有足够的光线和对比度",
            "避免在低光环境下进行对焦",
            "定期清洁摄像头镜头"
        ])
        
        with open(report_file, 'w', encoding='utf-8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        
        print(f"\n优化报告已保存: {report_file}")
        return report_file
    
    def run_complete_optimization(self):
        """运行完整的对焦优化流程"""
        print("\n" + "=" * 60)
        print("高级对焦优化器 - 完整优化流程")
        print("=" * 60)
        
        # 步骤1: 优化摄像头设置
        self.optimize_camera_settings()
        
        # 步骤2: 精细手动对焦
        manual_result = self.fine_tune_manual_focus()
        if manual_result:
            self.focus_history.append({
                'method': 'manual_fine_tune',
                'focus': manual_result[0],
                'score': manual_result[1]
            })
        
        # 步骤3: ROI对焦测试
        self.test_roi_focus()
        
        # 步骤4: 自适应搜索
        adaptive_result = self.adaptive_focus_search()
        if adaptive_result:
            self.focus_history.append({
                'method': 'adaptive_search',
                'focus': adaptive_result[0],
                'score': adaptive_result[1]
            })
        
        # 步骤5: 生成报告
        self.generate_focus_report()
        
        # 最终总结
        print("\n" + "=" * 60)
        print("优化完成总结:")
        print("=" * 60)
        
        if self.best_settings:
            print(f"最佳摄像头设置得分: {self.best_settings.get('score', 0):.2f}")
        
        if manual_result:
            print(f"手动对焦最佳得分: {manual_result[1]:.2f} (焦距: {manual_result[0]})")
        
        if adaptive_result:
            print(f"自适应搜索最佳得分: {adaptive_result[1]:.2f} (焦距: {adaptive_result[0]})")
        
        # 推荐最佳方案
        best_method = "未知"
        best_score = 0
        
        for record in self.focus_history:
            if record['score'] > best_score:
                best_score = record['score']
                best_method = record['method']
        
        print(f"\n推荐使用: {best_method} (得分: {best_score:.2f})")
        
        print("\n生成的测试图像:")
        for filename in os.listdir('.'):
            if (filename.startswith('optimized_') or 
                filename.startswith('manual_focus_') or 
                filename.startswith('adaptive_') or 
                filename.startswith('roi_')) and filename.endswith('.jpg'):
                print(f"  - {filename}")
    
    def cleanup(self):
        """清理资源"""
        if self.cap:
            self.cap.release()
            print("摄像头资源已释放")

def main():
    if len(sys.argv) > 1 and (sys.argv[1] == '--help' or sys.argv[1] == '-h'):
        print("高级对焦优化器")
        print("专门针对自动对焦效果不佳的摄像头设计")
        print("")
        print("用法:")
        print("  python3 advanced_focus_optimizer.py [camera_id]")
        print("")
        print("功能:")
        print("  - 优化摄像头设置 (曝光、亮度、对比度等)")
        print("  - 精细手动对焦调节")
        print("  - ROI区域对焦测试")
        print("  - 自适应对焦搜索算法")
        print("  - 生成详细优化报告")
        return
    
    # 解析摄像头ID
    camera_id = 0
    if len(sys.argv) > 1:
        try:
            camera_id = int(sys.argv[1])
        except ValueError:
            print(f"无效的摄像头ID: {sys.argv[1]}，使用默认值 0")
    
    print(f"摄像头ID: {camera_id}")
    
    # 创建优化器
    optimizer = AdvancedFocusOptimizer()
    
    try:
        # 初始化摄像头
        if not optimizer.init_camera(camera_id):
            print("\n摄像头初始化失败，程序退出")
            return
        
        # 运行完整优化
        optimizer.run_complete_optimization()
        
    except KeyboardInterrupt:
        print("\n用户中断优化")
    except Exception as e:
        print(f"\n优化过程中出现错误: {e}")
    finally:
        optimizer.cleanup()
        print("\n优化完成")

if __name__ == "__main__":
    main()