"""Chấm một model trên tập test: bắt được bao nhiêu xe (recall), đúng bao nhiêu (precision).

Dùng chung cho model COCO có sẵn và model tự train (ghép lớp theo tên), nên so được với nhau.
"""

import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CLASSES = ["bus", "car", "motorcycle", "truck"]


def iou(a, b):
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    if w <= 0 or h <= 0:
        return 0.0
    inter = w * h
    return inter / ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter)


def match(truth, pred, thr=0.5):
    """truth: [(lớp, khung)], pred: [(lớp, khung, điểm)]. Trả về các cặp (i_truth, i_pred) cùng lớp."""
    used, pairs = set(), []
    for j in sorted(range(len(pred)), key=lambda j: -pred[j][2]):
        best, best_iou = None, thr
        for i, (cls, box) in enumerate(truth):
            if i not in used and cls == pred[j][0]:
                v = iou(box, pred[j][1])
                if v >= best_iou:
                    best, best_iou = i, v
        if best is not None:
            used.add(best)
            pairs.append((best, j))
    return pairs


def read_truth(path, w, h):
    out = []
    for line in path.read_text().splitlines():
        c, x, y, bw, bh = line.split()
        x, y, bw, bh = float(x) * w, float(y) * h, float(bw) * w, float(bh) * h
        out.append((CLASSES[int(c)], (x - bw / 2, y - bh / 2, x + bw / 2, y + bh / 2)))
    return out


def score(weights, data, split="test", conf=0.25, imgsz=640):
    """Trả về {lớp: [đúng, số xe thật, số khung máy vẽ]}."""
    from ultralytics import YOLO

    model = YOLO(str(weights))
    ids = [i for i, n in model.names.items() if n in CLASSES]
    images = sorted((data / "images" / split).glob("*.jpg"))
    if not images:
        raise SystemExit(f"Không có ảnh trong {data / 'images' / split} (chạy src/merge_data.py trước)")
    total = {c: [0, 0, 0] for c in CLASSES}
    for start in range(0, len(images), 16):
        batch = images[start:start + 16]
        results = model.predict([str(f) for f in batch], conf=conf, imgsz=imgsz, classes=ids, verbose=False)
        for f, r in zip(batch, results):
            h, w = r.orig_shape
            truth = read_truth(data / "labels" / split / f"{f.stem}.txt", w, h)
            pred = [(model.names[int(c)], box, p) for c, box, p in
                    zip(r.boxes.cls.tolist(), r.boxes.xyxy.tolist(), r.boxes.conf.tolist())]
            for cls, _ in truth:
                total[cls][1] += 1
            for cls, _, _ in pred:
                total[cls][2] += 1
            for i, _ in match(truth, pred):
                total[truth[i][0]][0] += 1
    return total


def report(total):
    rows = list(total.items()) + [("tất cả", [sum(v[k] for v in total.values()) for k in range(3)])]
    print(f"{'lớp':<10}{'xe thật':>8}{'recall':>8}{'precision':>11}")
    for name, (hit, real, drawn) in rows:
        print(f"{name:<10}{real:>8}{hit / real if real else 0:>8.1%}{hit / drawn if drawn else 0:>11.1%}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("weights", nargs="?", default=ROOT / "yolo26n.pt")
    p.add_argument("--data", type=Path, default=ROOT / "datasets" / "vn_merged")
    p.add_argument("--split", default="test", choices=["val", "test"])
    p.add_argument("--conf", type=float, default=0.25)
    p.add_argument("--imgsz", type=int, default=640)
    a = p.parse_args()
    report(score(a.weights, a.data, a.split, a.conf, a.imgsz))


if __name__ == "__main__":
    main()
