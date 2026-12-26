# 图像预处理（本地 OpenCV，算力免费）
# P1 为占位骨架：先直接返回原图，验证判题链路；P2 逐步补齐
import numpy as np


def preprocess(image_bytes: bytes) -> bytes:
    """整页预处理：透视纠偏 / 去阴影 / 对比度增强

    TODO(P1) 建议顺序：
    1. cv2.imdecode 读图
    2. 灰度 + 自适应阈值找纸张轮廓（cv2.findContours）
    3. cv2.getPerspectiveTransform 透视矫正
    4. 去阴影：图像形态学（cv2.morphologyEx 顶帽/底帽）或 divide 光照均衡
    5. 对比度增强：CLAHE（cv2.createCLAHE）
    6. cv2.imencode('.jpg') 返回
    """
    return image_bytes


def align_to_reference(photo_bytes: bytes, reference_bytes: bytes):
    """TODO(P2) 参考图配准：把模板预标题区坐标映射到学生照片

    思路：
    1. ORB/SIFT 特征提取 + BFMatcher 匹配
    2. cv2.findHomography(RANSAC) 求透视变换矩阵
    3. 模板 reference_boxes 经矩阵变换得到照片上的题区坐标
    同一练习册/试卷复用一次标注，全班 50 份都可复用。
    """
    raise NotImplementedError("P2 实现：参考图配准定位")
