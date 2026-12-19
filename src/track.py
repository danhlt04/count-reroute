"""Buổi 1: phát hiện + theo dõi xe trong video, mỗi xe một khung và một ID."""

import argparse
import json
import os
import statistics
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Giữ cấu hình Ultralytics trong project (mặc định nó ghi vào AppData).
os.environ.setdefault("YOLO_CONFIG_DIR", str(ROOT / ".ultralytics"))

VEHICLE_NAMES = {"car", "motorcycle", "bus", "truck"}


def vehicle_ids(model):
    """Số lớp xe của model, tra theo tên (model COCO và model tự train đánh số khác nhau)."""
    return [i for i, name in model.names.items() if name in VEHICLE_NAMES]
# Có model train thêm ảnh xe Việt Nam thì dùng (file không nằm trong git); DEM_XE_MODEL để chọn file khác.
MODEL = os.environ.get("DEM_XE_MODEL") or ("yolo26n-vn.pt" if (ROOT / "yolo26n-vn.pt").is_file() else "yolo26n.pt")
TRACKERS = {"moi": "ultralytics-tracker.yaml", "bytetrack": "bytetrack.yaml"}


def summarize(frames_ids, short=10):
    """Tóm tắt độ ổn định ID. frames_ids: mỗi khung hình là một list ID.

    Đây chỉ là số đo thay thế (không có nhãn đúng): cùng một video, ít ID hơn
    và track dài hơn thường nghĩa là ít bị đổi ID hơn.
    """
    lengths = {}
    for ids in frames_ids:
        for i in ids:
            lengths[i] = lengths.get(i, 0) + 1
    n = len(frames_ids)
    return {
        "frames": n,
        "ids": len(lengths),
        "median_len": statistics.median(lengths.values()) if lengths else 0,
        "short_ids": sum(1 for v in lengths.values() if v < short),
        "avg_per_frame": sum(map(len, frames_ids)) / n if n else 0,
    }


def run(video, tracker, out, weights=MODEL, conf=0.1, progress=None):
    """progress: hàm nhận tỉ lệ 0..1 để hiện thanh tiến trình."""
    import cv2
    from ultralytics import YOLO, settings

    settings.update({"sync": False})  # không gửi thống kê sử dụng
    cap = cv2.VideoCapture(str(video))
    fps = cap.get(cv2.CAP_PROP_FPS)
    total = cap.get(cv2.CAP_PROP_FRAME_COUNT)
    cap.release()
    if not 0 < fps <= 120:
        fps = 30

    model = YOLO(str(ROOT / weights))
    writer = None
    frames_ids = []
    detections = []  # mỗi khung: [id, loại, x, y, rộng]; (x, y) là điểm giữa cạnh dưới của khung xe
    size = None
    start = time.perf_counter()
    for r in model.track(str(video), tracker=TRACKERS[tracker], classes=vehicle_ids(model),
                         conf=conf, stream=True, verbose=False):
        frames_ids.append([] if r.boxes.id is None else r.boxes.id.int().tolist())
        b = r.boxes
        detections.append([] if b.id is None else [
            [int(i), r.names[int(c)], round((x1 + x2) / 2), round(y2), round(x2 - x1)]
            for i, c, (x1, _, x2, y2) in zip(b.id.tolist(), b.cls.tolist(), b.xyxy.tolist())])
        img = r.plot(line_width=2, conf=False)
        if writer is None:
            out.parent.mkdir(parents=True, exist_ok=True)
            h, w = img.shape[:2]
            size = [w, h]
            writer = cv2.VideoWriter(str(out), cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
            if not writer.isOpened():
                raise SystemExit(f"Không ghi được video: {out}")
        writer.write(img)
        if progress and total > 0:
            progress(min(len(frames_ids) / total, 1.0))
    if writer is None:
        raise SystemExit(f"Không đọc được khung hình nào từ: {video}")
    writer.release()
    # Lưu lại để đổi vạch đếm mà không phải chạy model lần nữa.
    out.with_suffix(".json").write_text(json.dumps({"size": size, "fps": fps, "frames": detections}), encoding="utf-8")

    stats = summarize(frames_ids)
    stats["speed_fps"] = len(frames_ids) / (time.perf_counter() - start)
    return stats


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("video", type=Path)
    p.add_argument("--tracker", choices=TRACKERS, default="bytetrack")
    p.add_argument("--out", type=Path)
    a = p.parse_args()
    if not a.video.is_file():
        raise SystemExit(f"Không thấy video: {a.video}")
    out = a.out or ROOT / "runs" / f"{a.video.stem}-{a.tracker}.mp4"
    s = run(a.video.resolve(), a.tracker, out.resolve())
    print(f"{a.tracker}: {s['frames']} khung | {s['ids']} ID | track trung vị {s['median_len']} khung | "
          f"{s['short_ids']} ID ngắn (<10 khung) | {s['avg_per_frame']:.1f} xe/khung | {s['speed_fps']:.1f} FPS")
    print(f"Video kết quả: {out}")


if __name__ == "__main__":
    main()
