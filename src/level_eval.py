"""Đo app báo vắng / đông / kẹt đúng bao nhiêu phần trăm.

python src/level_eval.py cat      cắt video trong videos/ thành đoạn 10 giây
python src/level_eval.py cham     bạn xem từng đoạn và chấm (1 vắng, 2 đông, 3 kẹt, 0 bỏ, q nghỉ)
python src/level_eval.py diem     so với app; thêm --weights yolo26n-vn.pt để thử model khác

Video và nhãn nằm trong videos/nhan/ (không lên git).
"""

import argparse
import csv
import json
import random
import sys
from collections import Counter
from pathlib import Path

import cv2

from level import analyze, overall
from track import ROOT, run

LEVELS = ["vắng", "đông", "kẹt"]
SKIP = "bỏ"
KEYS = {ord("1"): "vắng", ord("2"): "đông", ord("3"): "kẹt", ord("0"): SKIP}
FOLDER = ROOT / "videos" / "nhan"


def read_labels(folder):
    """Trả về {tên đoạn: (video gốc, nhãn)}; nhãn rỗng là chưa chấm."""
    path = folder / "nhan.csv"
    if not path.is_file():
        return {}
    # utf-8-sig: mở bằng Excel rồi lưu lại vẫn đọc được.
    with path.open(encoding="utf-8-sig", newline="") as f:
        return {r["doan"]: (r["video"], r["nhan"].strip()) for r in csv.DictReader(f)}


def write_labels(folder, labels):
    temp = folder / "nhan.tmp"
    with temp.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["doan", "video", "nhan"])
        writer.writerows([clip, *labels[clip]] for clip in sorted(labels))
    temp.replace(folder / "nhan.csv")  # tắt giữa chừng cũng không hỏng nhãn đã chấm


def pick(total, most):
    """Chọn tối đa `most` số trong range(total), rải đều."""
    if total <= most:
        return list(range(total))
    return [int(i * total / most) for i in range(most)]


def cut(videos, folder, seconds=10, most=12):
    """Cắt mỗi video thành các đoạn; đoạn đã có thì giữ nguyên cả nhãn. Trả về số đoạn mới."""
    folder.mkdir(parents=True, exist_ok=True)
    labels = read_labels(folder)
    new = 0
    for video in videos:
        cap = cv2.VideoCapture(str(video))
        fps = cap.get(cv2.CAP_PROP_FPS)
        if not 0 < fps <= 120:
            fps = 30
        size = round(seconds * fps)
        total = 0  # đếm thật, vì số khung ghi trong file webm hay sai
        while cap.grab():
            total += 1
        cap.release()
        # Đoạn cuối ngắn hơn nửa độ dài thì bỏ.
        count = (total + size // 2) // size
        wanted = {f"{video.stem}-{i:03d}.mp4": i for i in pick(count, most)}
        wanted = {name: i for name, i in wanted.items() if name not in labels}
        if not wanted:
            continue
        cap = cv2.VideoCapture(str(video))
        shape = (int(cap.get(3)), int(cap.get(4)))
        starts = {i: name for name, i in wanted.items()}
        writer = None
        for n in range(total):
            ok, frame = cap.read()
            if not ok:
                break
            if n % size == 0:
                if writer:
                    writer.release()
                    writer = None
                name = starts.get(n // size)
                if name:
                    writer = cv2.VideoWriter(str(folder / name), cv2.VideoWriter_fourcc(*"mp4v"), fps, shape)
                    if not writer.isOpened():
                        raise SystemExit(f"Không ghi được: {folder / name}")
                    labels[name] = (video.name, "")
                    new += 1
            if writer:
                writer.write(frame)
        if writer:
            writer.release()
        cap.release()
    write_labels(folder, labels)
    return new


def play(path, title):
    """Phát lặp một đoạn tới khi bấm phím hợp lệ; trả về nhãn, hoặc None nếu muốn nghỉ."""
    window = "cham: 1 vang | 2 dong | 3 ket | 0 bo | q nghi"  # cửa sổ OpenCV không hiện được dấu
    while True:
        cap = cv2.VideoCapture(str(path))
        delay = max(1, round(1000 / (cap.get(cv2.CAP_PROP_FPS) or 30)))
        shown = False
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            shown = True
            scale = min(1.0, 1280 / frame.shape[1])
            frame = cv2.resize(frame, None, fx=scale, fy=scale)
            cv2.putText(frame, title, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 255), 2)
            cv2.imshow(window, frame)
            key = cv2.waitKey(delay) & 0xFF
            closed = cv2.getWindowProperty(window, cv2.WND_PROP_VISIBLE) < 1
            if key in KEYS or key == ord("q") or closed:
                cap.release()
                return KEYS.get(key)
        cap.release()
        if not shown:
            raise SystemExit(f"Không đọc được: {path}")


def label(folder, show=play):
    labels = read_labels(folder)
    todo = [c for c, (_, level) in labels.items() if not level and (folder / c).is_file()]
    random.shuffle(todo)  # xáo trộn để không chấm theo đà của đoạn trước
    done = 0
    for n, clip in enumerate(todo, 1):
        answer = show(folder / clip, f"{n}/{len(todo)}")
        if answer is None:
            break
        labels[clip] = (labels[clip][0], answer)
        write_labels(folder, labels)
        done += 1
    cv2.destroyAllWindows()
    return done, len(todo) - done


def predict(frames, fps, busy=8, slow=0.5):
    return overall(analyze(frames, fps, busy=busy, slow=slow))


def accuracy(items, busy, slow):
    """items: list (video gốc, nhãn đúng, frames, fps)."""
    return sum(predict(f, fps, busy, slow) == truth for _, truth, f, fps in items) / len(items)


def best(items):
    """Ngưỡng đúng nhiều nhất; hoà thì lấy ngưỡng gần mặc định nhất."""
    grid = [(busy, slow / 10) for busy in range(2, 31) for slow in range(1, 21)]
    return max(grid, key=lambda g: (accuracy(items, *g), -abs(g[0] - 8), -abs(g[1] - 0.5)))


def cross_check(items):
    """Chọn ngưỡng trên các video khác rồi mới chấm video này, để khỏi tự chấm điểm cho mình."""
    videos = sorted({i[0] for i in items})
    if len(videos) < 2:
        return None
    right = 0
    for video in videos:
        busy, slow = best([i for i in items if i[0] != video])
        test = [i for i in items if i[0] == video]
        right += round(accuracy(test, busy, slow) * len(test))
    return right / len(items)


def report(rows):
    """rows: list (đoạn, nhãn đúng, app báo). Trả về chuỗi để in."""
    right = sum(truth == guess for _, truth, guess in rows)
    table = Counter((truth, guess) for _, truth, guess in rows)
    lines = [f"Đúng {right}/{len(rows)} đoạn = {right / len(rows):.0%}", "",
             "Bạn chấm \\ App báo" + "".join(f"{x:>7}" for x in LEVELS)]
    lines += [f"{t:<18}" + "".join(f"{table[t, g]:>7}" for g in LEVELS) for t in LEVELS]
    lines += [""] + [f"sai: {c} - bạn chấm {t}, app báo {g}" for c, t, g in rows if t != g]
    return "\n".join(lines)


def score(folder, weights, out):
    rows, items = [], []
    for clip, (video, truth) in sorted(read_labels(folder).items()):
        if truth not in LEVELS or not (folder / clip).is_file():
            continue
        # Lưu kết quả nhận diện theo từng model, lần sau chấm lại không phải chạy nữa.
        result = out / f"{Path(clip).stem}-{Path(weights).stem}.mp4"
        cache = result.with_suffix(".json")
        if not cache.is_file() or cache.stat().st_mtime < (folder / clip).stat().st_mtime:
            run(folder / clip, "bytetrack", result, weights=weights)
        data = json.loads(cache.read_text(encoding="utf-8"))
        rows.append((clip, truth, predict(data["frames"], data["fps"])))
        items.append((video, truth, data["frames"], data["fps"]))
    if not rows:
        raise SystemExit("Chưa có đoạn nào được chấm. Chạy: python src/level_eval.py cham")
    print(report(rows))
    busy, slow = best(items)
    checked = cross_check(items)
    print(f"\nThử đổi ngưỡng (đang dùng: số xe 8, tốc độ 0.5): tốt nhất là số xe {busy}, "
          f"tốc độ {slow} -> {accuracy(items, busy, slow):.0%} trên chính các đoạn này.")
    if checked is not None:
        print(f"Chọn ngưỡng trên video khác rồi mới chấm: {checked:.0%}. Đây mới là số nên tin.")
    missing = [x for x in LEVELS if x not in {r[1] for r in rows}]
    videos = len({i[0] for i in items})
    if len(rows) < 30 or videos < 5 or missing:
        print(f"\nLưu ý: mới {len(rows)} đoạn từ {videos} video"
              + (f", chưa có đoạn nào là {', '.join(missing)}" if missing else "")
              + " -> số chỉ để tham khảo.")


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("lenh", choices=["cat", "cham", "diem"])
    p.add_argument("videos", type=Path, nargs="*", help="chỉ dùng cho 'cat'; bỏ trống = mọi video trong videos/")
    p.add_argument("--weights", default="yolo26n.pt")
    a = p.parse_args(argv)

    if a.lenh == "cat":
        videos = a.videos or sorted(
            x for x in (ROOT / "videos").glob("*")
            if x.suffix.lower() in {".mp4", ".webm", ".avi", ".mov", ".mkv"} and not x.stem.endswith("-dem-tay"))
        missing = [str(v) for v in videos if not v.is_file()]
        if missing or not videos:
            raise SystemExit(f"Không thấy video: {', '.join(missing) or 'thư mục videos/ trống'}")
        print(f"Thêm {cut(videos, FOLDER)} đoạn, tổng {len(read_labels(FOLDER))} đoạn trong {FOLDER}")
    elif a.lenh == "cham":
        done, left = label(FOLDER)
        print(f"Vừa chấm {done} đoạn, còn {left} đoạn.")
    else:
        score(FOLDER, a.weights, ROOT / "runs" / "nhan")


if __name__ == "__main__":
    main()
