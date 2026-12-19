"""Camera trực tiếp: đọc luồng hình, theo dõi xe, ước lượng mức kẹt. Không lưu hình ảnh nào."""

import threading
import time
from collections import deque

import cv2

from level import analyze
from track import ROOT, TRACKERS, vehicle_ids, MODEL

IDLE = 15.0  # giây không ai lấy hình (đóng tab, đổi trang) thì tự nhả camera


def parse_source(text):
    """"0", "1" là webcam trên máy; còn lại là địa chỉ luồng hình (điện thoại, camera IP) hoặc file."""
    text = text.strip()
    return int(text) if text.isdigit() else text


class LatestFrame:
    """Luồng nền đọc liên tục và chỉ giữ khung mới nhất, để hình không bị trễ dần khi model chạy chậm."""

    def __init__(self, source):
        self.cap = cv2.VideoCapture(source)
        if not self.cap.isOpened():
            self.cap.release()
            raise ValueError("Không mở được camera hoặc địa chỉ này.")
        # File video đọc được nhanh hơn thời gian thực: hãm lại theo FPS của file.
        fps = self.cap.get(cv2.CAP_PROP_FPS)
        is_file = self.cap.get(cv2.CAP_PROP_FRAME_COUNT) > 0
        self.delay = 1 / fps if is_file and 0 < fps <= 120 else 0
        self.item, self.ended = None, False
        self.used = time.monotonic()
        self.stopped = threading.Event()
        self.thread = threading.Thread(target=self._read, daemon=True)
        self.thread.start()

    def _read(self):
        number, start = 0, time.monotonic()
        while not self.stopped.is_set() and time.monotonic() - self.used < IDLE:
            ok, frame = self.cap.read()
            if not ok:
                break
            number += 1
            self.item = (number, time.monotonic(), frame)
            if self.delay:  # hẹn theo đồng hồ, để thời gian đọc khung không làm file bị phát chậm
                self.stopped.wait(max(0.0, start + number * self.delay - time.monotonic()))
        self.ended = True
        self.cap.release()  # chỉ luồng này được đụng vào cap

    def latest(self):
        """(số thứ tự, lúc đọc, hình) hoặc None nếu chưa có khung nào."""
        self.used = time.monotonic()
        return self.item

    def close(self):
        self.stopped.set()
        self.thread.join(timeout=5)


class Meter:
    """Mức giao thông tính trên vài giây gần nhất."""

    def __init__(self, seconds=5.0):
        self.seconds = seconds
        self.frames = deque()

    def add(self, when, detections, busy=8, slow=0.5):
        """Thêm một khung; trả về dict như một đoạn của analyze(), hoặc None khi chưa đủ 3 giây."""
        self.frames.append((when, detections))
        while when - self.frames[0][0] > self.seconds:
            self.frames.popleft()
        span = when - self.frames[0][0]
        if span < min(3.0, self.seconds):
            return None
        fps = (len(self.frames) - 1) / span  # FPS thật, thay đổi theo máy
        [result] = analyze([d for _, d in self.frames], fps, window=len(self.frames) / fps + 1,
                           busy=busy, slow=slow)
        return {**result, "fps": fps}


class Watch:
    """Luồng nền chạy model trên mọi khung kịp xử lý, không phụ thuộc nhịp vẽ của giao diện.

    Xử lý thưa quá thì xe đi nhanh không được theo dõi: đếm thiếu và tốc độ lệch.
    """

    def __init__(self, reader, detector, meter, busy=8, slow=0.5):
        self.reader, self.detector, self.meter = reader, detector, meter
        self.busy, self.slow = busy, slow  # giao diện đổi được trong lúc chạy
        self.view, self.result, self.error = None, None, None
        self.seen = time.monotonic()
        self.stopped = threading.Event()
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def _run(self):
        number = 0
        try:
            while not self.stopped.is_set() and time.monotonic() - self.seen < IDLE:
                ended = self.reader.ended  # đọc trước khi lấy khung, để không bỏ sót khung cuối
                item = self.reader.latest()
                if item and item[0] != number:
                    number, when, frame = item
                    image, found = self.detector(frame)
                    self.view = image
                    self.result = self.meter.add(when, found, busy=self.busy, slow=self.slow)
                elif ended:
                    break
                else:
                    self.stopped.wait(0.005)
        except Exception as e:  # lỗi trong luồng nền phải hiện được lên giao diện
            self.error = str(e)
        finally:
            self.reader.close()

    @property
    def ended(self):
        return not self.thread.is_alive()

    def latest(self):
        """(hình BGR đã vẽ khung, kết quả của Meter); một trong hai có thể là None."""
        self.seen = time.monotonic()
        return self.view, self.result

    def close(self):
        self.stopped.set()
        self.thread.join(timeout=10)


class Detector:
    def __init__(self):
        from ultralytics import YOLO, settings

        settings.update({"sync": False})  # không gửi thống kê sử dụng
        self.model = YOLO(str(ROOT / MODEL))

    def __call__(self, frame):
        """Trả về (hình đã vẽ khung, [[id, loại, x, y, rộng], ...])."""
        r = self.model.track(frame, persist=True, tracker=TRACKERS["bytetrack"], classes=vehicle_ids(self.model),
                             conf=0.1, verbose=False)[0]
        b = r.boxes
        found = [] if b.id is None else [
            [int(i), r.names[int(c)], round((x1 + x2) / 2), round(y2), round(x2 - x1)]
            for i, c, (x1, _, x2, y2) in zip(b.id.tolist(), b.cls.tolist(), b.xyxy.tolist())]
        return r.plot(line_width=2, conf=False), found
