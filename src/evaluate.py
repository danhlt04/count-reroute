"""Buổi 5: so số máy đếm với số đếm tay.

--clip  tạo video chậm một nửa, chỉ có vạch (không có khung của máy) để đếm tay.
--xuong/--len  số đếm tay theo thứ tự: ô tô, xe máy, xe buýt, xe tải.
"""

import argparse
import json
from pathlib import Path

from count import count_crossings

KINDS = ["car", "motorcycle", "bus", "truck"]
NAMES = ["Ô tô", "Xe máy", "Xe buýt", "Xe tải"]
ROOT = Path(__file__).resolve().parent.parent


def compare(hand, machine):
    """Trả về các dòng (tên, tay, máy, lệch, % lệch); % là None khi đếm tay bằng 0."""
    pairs = [(name, hand[k], machine.get(k, 0)) for name, k in zip(NAMES, KINDS)]
    pairs.append(("Tổng", sum(hand.values()), sum(machine.get(k, 0) for k in KINDS)))
    return [(name, h, m, m - h, 100 * (m - h) / h if h else None) for name, h, m in pairs]


def make_clip(video, out, height):
    import cv2

    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        raise SystemExit(f"Không đọc được video: {video}")
    out.parent.mkdir(parents=True, exist_ok=True)
    w, h, fps = int(cap.get(3)), int(cap.get(4)), cap.get(5) or 30
    y = round(h * height / 100)
    writer = cv2.VideoWriter(str(out), cv2.VideoWriter_fourcc(*"mp4v"), fps / 2, (w, h))
    if not writer.isOpened():
        raise SystemExit(f"Không ghi được video: {out}")
    frames = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        cv2.line(frame, (0, y), (w, y), (0, 0, 255), max(2, w // 300))
        writer.write(frame)
        frames += 1
    cap.release()
    writer.release()
    return frames


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--clip", type=Path, help="video gốc để tạo bản đếm tay")
    p.add_argument("--result", type=Path, default=ROOT / "runs" / "a40-bytetrack.json")
    p.add_argument("--vach", type=int, default=70, help="độ cao vạch ngang, %% khung hình")
    p.add_argument("--xuong", type=int, nargs=4, metavar=("OTO", "XEMAY", "BUYT", "TAI"))
    p.add_argument("--len", type=int, nargs=4, dest="up", metavar=("OTO", "XEMAY", "BUYT", "TAI"))
    a = p.parse_args()

    if a.clip:
        if not a.clip.is_file():
            raise SystemExit(f"Không thấy video: {a.clip}")
        out = ROOT / "videos" / f"{a.clip.stem}-dem-tay.mp4"
        print(f"{make_clip(a.clip, out, a.vach)} khung -> {out}")
        return
    if a.xuong is None or a.up is None:
        p.error("cần cả --xuong và --len (hoặc dùng --clip)")

    if not a.result.is_file():
        raise SystemExit(f"Không thấy kết quả: {a.result} (chạy src/track.py trước)")
    data = json.loads(a.result.read_text(encoding="utf-8"))
    w, h = data["size"]
    y = h * a.vach / 100
    machine = count_crossings(data["frames"], (0, y), (w, y))
    for direction, values in (("xuống", a.xuong), ("lên", a.up)):
        print(f"\nChiều {direction}")
        print(f"{'Loại':<8}{'Tay':>5}{'Máy':>5}{'Lệch':>6}{'% lệch':>9}")
        for name, hand, count, diff, pct in compare(dict(zip(KINDS, values)), machine[direction]):
            print(f"{name:<8}{hand:>5}{count:>5}{diff:>+6}{'—' if pct is None else f'{pct:+.0f}%':>9}")


if __name__ == "__main__":
    main()
