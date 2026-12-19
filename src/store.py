"""Database SQLite: hàng đợi video cần xử lý và mức giao thông của từng camera."""

import sqlite3
from contextlib import closing
from datetime import datetime, timezone

CAMERA_NAME = r"^[\w-]{1,40}$"

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    camera TEXT NOT NULL,
    suffix TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'queued',  -- uploading, queued, running, done, error
    level TEXT,
    error TEXT,
    created TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS windows (
    job_id INTEGER NOT NULL REFERENCES jobs(id),
    start REAL NOT NULL,
    end REAL NOT NULL,
    count REAL NOT NULL,
    speed REAL,
    level TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS places (  -- vị trí camera trên bản đồ
    camera TEXT PRIMARY KEY,
    lat REAL NOT NULL,
    lon REAL NOT NULL,
    radius REAL NOT NULL  -- mét: đoạn đường quanh camera chịu mức kẹt của nó
);
"""


class Store:
    """Mỗi thao tác mở một kết nối riêng nên gọi được từ nhiều luồng."""

    def __init__(self, path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as db:
            db.executescript(SCHEMA)

    def _connect(self):
        db = sqlite3.connect(self.path, timeout=30)
        db.row_factory = sqlite3.Row
        return db

    def _query(self, sql, args=()):
        with closing(self._connect()) as db, db:
            return [dict(row) for row in db.execute(sql, args).fetchall()]

    def add(self, camera, suffix):
        """Tạo việc mới, chưa cho worker lấy tới khi gọi ready() (file còn đang được đặt vào chỗ)."""
        created = datetime.now(timezone.utc).isoformat(timespec="seconds")
        return self._query("INSERT INTO jobs (camera, suffix, created, status) VALUES (?, ?, ?, 'uploading') RETURNING id",
                           (camera, suffix, created))[0]["id"]

    def ready(self, job_id):
        self._query("UPDATE jobs SET status = 'queued' WHERE id = ?", (job_id,))

    def claim(self):
        """Lấy việc cũ nhất đang chờ và đánh dấu đang chạy, trong một câu lệnh."""
        rows = self._query("""UPDATE jobs SET status = 'running' WHERE id =
            (SELECT id FROM jobs WHERE status = 'queued' ORDER BY id LIMIT 1) RETURNING *""")
        return rows[0] if rows else None

    def requeue_interrupted(self):
        """Máy chủ tắt giữa chừng thì việc dở dang được xếp hàng lại."""
        self._query("UPDATE jobs SET status = 'queued' WHERE status = 'running'")

    def finish(self, job_id, level, windows):
        with closing(self._connect()) as db, db:  # ghi cả hai bảng hoặc không ghi gì
            db.execute("DELETE FROM windows WHERE job_id = ?", (job_id,))
            db.executemany("INSERT INTO windows VALUES (?, ?, ?, ?, ?, ?)",
                           [(job_id, w["start"], w["end"], w["count"], w["speed"], w["level"]) for w in windows])
            db.execute("UPDATE jobs SET status = 'done', level = ?, error = NULL WHERE id = ?", (level, job_id))

    def fail(self, job_id, error):
        self._query("UPDATE jobs SET status = 'error', error = ? WHERE id = ?", (error, job_id))

    def job(self, job_id):
        rows = self._query("SELECT * FROM jobs WHERE id = ?", (job_id,))
        if not rows:
            return None
        windows = self._query("SELECT start, end, count, speed, level FROM windows WHERE job_id = ? ORDER BY start",
                              (job_id,))
        return {**rows[0], "windows": windows}

    def place(self, camera, lat, lon, radius):
        self._query("INSERT OR REPLACE INTO places VALUES (?, ?, ?, ?)", (camera, lat, lon, radius))

    def unplace(self, camera):
        self._query("DELETE FROM places WHERE camera = ?", (camera,))

    def cameras(self):
        """Mỗi camera: vị trí (nếu đã đặt) và mức của video gửi sau cùng trong các video đã xử lý xong."""
        return self._query("""SELECT n.camera, j.level, j.id AS job_id, j.created, p.lat, p.lon, p.radius
            FROM (SELECT camera FROM jobs WHERE status = 'done' UNION SELECT camera FROM places) n
            LEFT JOIN jobs j ON j.id = (SELECT MAX(id) FROM jobs WHERE camera = n.camera AND status = 'done')
            LEFT JOIN places p ON p.camera = n.camera
            ORDER BY n.camera""")

    def history(self, camera):
        return self._query("SELECT id AS job_id, status, level, created FROM jobs WHERE camera = ? ORDER BY id DESC",
                           (camera,))
