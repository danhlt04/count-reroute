"""Máy chủ API: nhận video của từng camera, xử lý ở nền, trả mức giao thông.

Chạy: python src/api.py  (tài liệu thử trực tiếp: http://127.0.0.1:8000/docs)
Chưa có đăng nhập nên chỉ nghe trên máy này. Chạy đúng một tiến trình máy chủ.
"""

import json
import logging
import shutil
import tempfile
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi import Path as PathParam
from pydantic import BaseModel, Field

from level import analyze, overall
from store import CAMERA_NAME, Store
from track import ROOT, run

SUFFIXES = {".mp4", ".webm", ".avi", ".mov", ".mkv"}
MAX_BYTES = 500 * 1024 * 1024
log = logging.getLogger("dem-xe")


class Location(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    radius: float = Field(100, ge=20, le=500)


def process_next(store, folder, runner):
    """Xử lý một video đang chờ. Trả về False nếu hàng đợi trống."""
    job = store.claim()
    if not job:
        return False
    source = folder / f"{job['id']}-goc{job['suffix']}"
    out = folder / f"{job['id']}.mp4"
    try:
        runner(source, "bytetrack", out)
        data = json.loads(out.with_suffix(".json").read_text(encoding="utf-8"))
        windows = analyze(data["frames"], data["fps"])
        store.finish(job["id"], overall(windows), windows)
    except (Exception, SystemExit) as e:  # một video hỏng không được làm dừng hàng đợi
        log.exception("Lỗi khi xử lý video số %s", job["id"])
        store.fail(job["id"], f"Không xử lý được video ({type(e).__name__})")
    return True


def create_app(folder=ROOT / "runs" / "api", runner=run, start_worker=True):
    store = Store(folder / "dem-xe.db")
    wake, stop = threading.Event(), threading.Event()

    def work():
        while not stop.is_set():
            wake.clear()
            try:
                if process_next(store, folder, runner):
                    continue
            except Exception:  # ví dụ database đang bị khoá: ghi log rồi thử lại
                log.exception("Lỗi hàng đợi")
            wake.wait(2)

    @asynccontextmanager
    async def lifespan(_):
        thread = None
        if start_worker:
            store.requeue_interrupted()
            thread = threading.Thread(target=work, daemon=True)
            thread.start()
        yield
        stop.set()
        wake.set()
        if thread:
            thread.join(timeout=5)

    app = FastAPI(title="dem-xe", lifespan=lifespan)
    app.state.store = store

    @app.post("/videos", status_code=202)
    def upload(camera: str = Form(pattern=CAMERA_NAME), file: UploadFile = File()):
        # Tên file người gửi chỉ dùng để lấy đuôi; file lưu theo số thứ tự.
        suffix = "." + (file.filename or "").rsplit(".", 1)[-1].lower()
        if suffix not in SUFFIXES:
            raise HTTPException(415, f"Chỉ nhận: {', '.join(sorted(SUFFIXES))}")
        if not file.size:
            raise HTTPException(400, "File rỗng")
        if file.size > MAX_BYTES:
            raise HTTPException(413, "Video lớn hơn 500 MB")
        # Ghi file xong mới xếp hàng, để worker không lấy phải file đang ghi dở.
        with tempfile.NamedTemporaryFile(dir=folder, delete=False) as temp:
            shutil.copyfileobj(file.file, temp)
        job_id = store.add(camera, suffix)
        shutil.move(temp.name, folder / f"{job_id}-goc{suffix}")
        store.ready(job_id)
        wake.set()
        return {"id": job_id, "status": "queued"}

    @app.get("/jobs/{job_id}")
    def job(job_id: int):
        found = store.job(job_id)
        if not found:
            raise HTTPException(404, "Không có việc này")
        return found

    @app.get("/cameras")
    def cameras():
        return store.cameras()

    @app.put("/cameras/{camera}/location")
    def locate(location: Location, camera: str = PathParam(pattern=CAMERA_NAME)):
        store.place(camera, location.lat, location.lon, location.radius)
        return {"camera": camera, **location.model_dump()}

    @app.get("/cameras/{camera}/history")
    def history(camera: str):
        rows = store.history(camera)
        if not rows:
            raise HTTPException(404, "Chưa có video nào của camera này")
        return rows

    return app


if __name__ == "__main__":
    import uvicorn

    # Video tải lên được chép tạm trước khi tới code của mình: giữ file tạm trong project.
    (ROOT / ".tmp").mkdir(exist_ok=True)
    tempfile.tempdir = str(ROOT / ".tmp")
    uvicorn.run(create_app(), host="127.0.0.1", port=8000)
