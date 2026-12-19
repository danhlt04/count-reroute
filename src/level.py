"""Buổi 3: số xe trong khung + tốc độ -> vắng / đông / kẹt."""

import math
import statistics
from collections import Counter

import cv2
import numpy as np


def analyze(frames, fps, window=5.0, busy=8, slow=0.5):
    """Phân mức từng đoạn `window` giây.

    frames: mỗi khung là list [id, loại, x, y, rộng]. Tốc độ tính bằng "bề rộng xe / giây"
    (xe ở xa nhỏ hơn và cũng dịch ít pixel hơn, nên đỡ lệch theo phối cảnh).
    Ít hơn `busy` xe -> vắng; đủ đông và chậm hơn `slow` -> kẹt; còn lại -> đông.
    """
    step = max(1, round(fps))  # so vị trí cách nhau khoảng 1 giây để bớt rung khung
    size = max(1, round(window * fps))
    positions = [{d[0]: d for d in frame} for frame in frames]
    result = []
    for start in range(0, len(frames), size):
        end = min(start + size, len(frames))
        speeds = {}
        for n in range(max(start, step), end):
            for i, d in positions[n].items():
                old = positions[n - step].get(i)
                if old:
                    width = max((d[4] + old[4]) / 2, 1)
                    moved = math.dist(d[2:4], old[2:4]) / width
                    speeds.setdefault(i, []).append(moved * fps / step)
        count = sum(len(positions[n]) for n in range(start, end)) / (end - start)
        speed = statistics.median(map(statistics.median, speeds.values())) if speeds else None
        if count < busy:
            level = "vắng"
        elif speed is not None and speed < slow:
            level = "kẹt"
        else:
            level = "đông"
        result.append({"start": start / fps, "end": end / fps, "count": count,
                       "speed": speed, "level": level})
    return result


def outline(points):
    """Đường bao ngoài của các điểm đã bấm, để bấm theo thứ tự nào cũng ra cùng một vùng."""
    if len(points) < 3:
        return list(points)
    return [tuple(p) for p in cv2.convexHull(np.array(points, np.int32))[:, 0].tolist()]


def inside(frames, polygon):
    """Chỉ giữ xe có điểm (giữa cạnh dưới khung) nằm trong vùng đo; dưới 3 đỉnh thì giữ tất cả."""
    if len(polygon) < 3:
        return frames
    area = np.array(outline(polygon), np.float32)
    return [[d for d in frame if cv2.pointPolygonTest(area, (d[2], d[3]), False) >= 0] for frame in frames]


def overall(windows):
    """Mức chiếm nhiều thời gian nhất; hoà thì lấy mức nặng hơn."""
    time = Counter()
    for w in windows:
        time[w["level"]] += w["end"] - w["start"]
    return max(("kẹt", "đông", "vắng"), key=lambda k: time[k]) if windows else None
