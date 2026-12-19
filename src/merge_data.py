"""Gộp 3 bộ ảnh giao thông Việt Nam thành một bộ YOLO, chia tập theo camera.

Cần đã giải nén vào datasets/cantho, datasets/vn3, datasets/kaggle.
Kết quả: datasets/vn_merged (liên kết cứng, gần như không tốn thêm đĩa). --zip nén để tải lên Kaggle.
"""

import argparse
import os
import re
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# tên lớp trùng với COCO để app dùng được cả hai loại model
CLASSES = ["bus", "car", "motorcycle", "truck"]

# số lớp trong từng bộ -> tên lớp chung (đã kiểm bằng mắt trên ảnh cắt)
MAPS = {
    "cantho": {0: "bus", 1: "car", 2: "motorcycle", 3: "truck"},
    "vn3": {0: "car", 1: "motorcycle", 2: "truck", 3: "bus"},
    "day": {0: "motorcycle", 1: "car", 2: "bus", 3: "truck"},
    "night": {4: "motorcycle", 5: "car", 6: "bus", 7: "truck"},
}
# camera giữ riêng, không bao giờ vào train (mỗi nhóm có cả ngày và đêm)
TEST_CAMS = {"07", "21", "05", "13"}
VAL_CAMS = {"06", "08"}
LIMIT = {"train": 300, "val": 150, "test": 150}  # số khung tối đa mỗi camera
VN3_LAST = 816  # ảnh số lớn hơn lẫn nhiều đường Iran, Trung Quốc


def split_of(cam):
    return "test" if cam in TEST_CAMS else "val" if cam in VAL_CAMS else "train"


def spread(items, limit):
    """Lấy tối đa `limit` phần tử rải đều, giữ thứ tự."""
    if len(items) <= limit:
        return list(items)
    return [items[i * len(items) // limit] for i in range(limit)]


def vn3_keep(name):
    m = re.match(r"(\d+)_", name)
    return bool(m) and int(m[1]) <= VN3_LAST


def remap(text, source):
    """Đổi số lớp sang bộ lớp chung; dòng lớp lạ hoặc sai định dạng thì báo lỗi."""
    out = []
    for line in text.split("\n"):
        parts = line.split()
        if not parts:
            continue
        if len(parts) != 5 or int(parts[0]) not in MAPS[source]:
            raise ValueError(f"nhãn lạ trong bộ {source}: {line!r}")
        out.append(" ".join([str(CLASSES.index(MAPS[source][int(parts[0])])), *parts[1:]]))
    return "".join(f"{line}\n" for line in out)


def collect(data):
    """Trả về các bộ (tập, ảnh, nhãn, nguồn, tên mới)."""
    for source in ("cantho", "vn3"):
        for img in sorted((data / source).glob("*/images/*.jpg")):
            if source == "vn3" and not vn3_keep(img.name):
                continue
            label = img.parent.parent / "labels" / f"{img.stem}.txt"
            yield "train", img, label, source, f"{source}_{img.name}"
    for source, folder in (("day", "daytime-dataset/daytime"), ("night", "nighttime-dataset/nighttime")):
        cams = {}
        for img in sorted((data / "kaggle" / folder).glob("cam_*.jpg")):
            m = re.match(r"cam_(\d+)_(\d+)", img.name)
            # ảnh đêm có nhiều bản tăng cường của cùng một khung: chỉ giữ một
            cams.setdefault(m[1], {}).setdefault(int(m[2]), img)
        for cam, frames in sorted(cams.items()):
            split = split_of(cam)
            for img in spread([frames[n] for n in sorted(frames)], LIMIT[split]):
                yield split, img, img.with_suffix(".txt"), source, f"{source}_{img.name}"


def link(src, dst):
    try:
        os.link(src, dst)
    except OSError:
        shutil.copyfile(src, dst)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data", type=Path, default=ROOT / "datasets")
    p.add_argument("--zip", action="store_true", help="nén thêm datasets/vn_merged.zip")
    a = p.parse_args()

    out = a.data / "vn_merged"
    if out.exists():
        raise SystemExit(f"Đã có {out}; xóa thư mục này rồi chạy lại.")
    for split in LIMIT:
        (out / "images" / split).mkdir(parents=True)
        (out / "labels" / split).mkdir(parents=True)
    images = {s: 0 for s in LIMIT}
    boxes = {s: [0] * len(CLASSES) for s in LIMIT}
    skipped = 0
    for split, img, label, source, name in collect(a.data):
        if not label.is_file():
            skipped += 1
            continue
        text = remap(label.read_text(), source)
        link(img, out / "images" / split / name)
        (out / "labels" / split / f"{Path(name).stem}.txt").write_text(text)
        images[split] += 1
        for line in text.splitlines():
            boxes[split][int(line.split()[0])] += 1
    (out / "data.yaml").write_text(
        f"path: {out.as_posix()}\ntrain: images/train\nval: images/val\ntest: images/test\nnames: {CLASSES}\n"
    )
    for split in LIMIT:
        print(split, images[split], "ảnh", dict(zip(CLASSES, boxes[split])))
    print("bỏ vì thiếu nhãn:", skipped)

    if a.zip:
        target = a.data / "vn_merged.zip"
        with zipfile.ZipFile(target, "w", zipfile.ZIP_STORED) as z:
            for f in sorted(out.rglob("*")):
                if f.is_file():
                    z.write(f, f.relative_to(out).as_posix())
        print(f"{target}: {target.stat().st_size / 1e6:.0f} MB")


if __name__ == "__main__":
    main()
