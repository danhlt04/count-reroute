import json
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from fastapi.testclient import TestClient  # noqa: E402

from api import create_app, process_next  # noqa: E402


def fake_runner(source, tracker, out):
    """Giả lập model: nội dung file quyết định có bao nhiêu xe đứng yên."""
    text = source.read_bytes().decode()
    if text == "hong":
        raise SystemExit("không đọc được")
    frame = [[i, "car", i * 30, 50, 20] for i in range(int(text))]
    out.with_suffix(".json").write_text(json.dumps({"fps": 10, "frames": [frame] * 60}), encoding="utf-8")


class ApiTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.app = create_app(self.folder, runner=fake_runner, start_worker=False)
        self.client = TestClient(self.app)

    def send(self, camera, content, name="a.mp4"):
        return self.client.post("/videos", data={"camera": camera}, files={"file": (name, content)})

    def work(self):
        return process_next(self.app.state.store, self.folder, fake_runner)

    def test_upload_is_queued_then_processed(self):
        job = self.send("cau-A", b"12").json()["id"]
        self.assertEqual(self.client.get(f"/jobs/{job}").json()["status"], "queued")
        self.assertTrue(self.work())
        result = self.client.get(f"/jobs/{job}").json()
        self.assertEqual((result["status"], result["level"]), ("done", "kẹt"))
        self.assertEqual(len(result["windows"]), 2)
        self.assertFalse(self.work())

    def test_camera_shows_latest_finished_video(self):
        for camera, content in (("A", b"12"), ("B", b"1"), ("A", b"2")):
            self.send(camera, content)
        while self.work():
            pass
        self.send("B", b"12")  # chưa xử lý xong nên chưa đổi trạng thái camera B
        levels = {c["camera"]: c["level"] for c in self.client.get("/cameras").json()}
        self.assertEqual(levels, {"A": "vắng", "B": "vắng"})
        self.assertEqual(len(self.client.get("/cameras/A/history").json()), 2)

    def test_camera_location(self):
        url = "/cameras/A/location"
        self.assertEqual(self.client.put(url, json={"lat": 12.25, "lon": 109.19}).status_code, 200)
        [camera] = self.client.get("/cameras").json()
        self.assertEqual((camera["level"], camera["lat"], camera["radius"]), (None, 12.25, 100))
        self.send("A", b"12")
        self.work()
        self.client.put(url, json={"lat": 12.3, "lon": 109.19, "radius": 50})
        [camera] = self.client.get("/cameras").json()
        self.assertEqual((camera["level"], camera["lat"], camera["radius"]), ("kẹt", 12.3, 50))
        self.assertEqual(self.client.put(url, json={"lat": 100, "lon": 0}).status_code, 422)
        self.assertEqual(self.client.put("/cameras/a b/location", json={"lat": 1, "lon": 1}).status_code, 422)
        self.app.state.store.unplace("A")
        self.assertIsNone(self.client.get("/cameras").json()[0]["lat"])

    def test_broken_video_does_not_stop_queue(self):
        bad = self.send("A", b"hong").json()["id"]
        good = self.send("A", b"12").json()["id"]
        with self.assertLogs("dem-xe", "ERROR"):
            self.work()
        self.work()
        self.assertEqual(self.client.get(f"/jobs/{bad}").json()["status"], "error")
        self.assertEqual(self.client.get(f"/jobs/{good}").json()["status"], "done")

    def test_interrupted_job_runs_again(self):
        job = self.send("A", b"1").json()["id"]
        store = self.app.state.store
        store.claim()  # máy chủ tắt khi đang xử lý
        self.assertIsNone(store.claim())
        store.requeue_interrupted()
        self.assertTrue(self.work())
        self.assertEqual(store.job(job)["status"], "done")

    def test_rejects_bad_input(self):
        self.assertEqual(self.send("../x", b"1").status_code, 422)
        self.assertEqual(self.send("A", b"1", "virus.exe").status_code, 415)
        self.assertEqual(self.send("A", b"").status_code, 400)
        self.assertEqual(self.client.get("/jobs/999").status_code, 404)
        self.assertEqual(self.client.get("/cameras/khong-co/history").status_code, 404)

    def test_client_file_name_cannot_choose_path(self):
        self.send("A", b"1", "../../ngoai.mp4")
        names = sorted(p.name for p in self.folder.iterdir() if p.suffix == ".mp4")
        self.assertEqual(names, ["1-goc.mp4"])


class WorkerThreadTest(unittest.TestCase):
    def test_background_thread_processes_upload(self):
        with tempfile.TemporaryDirectory() as temp:
            with TestClient(create_app(Path(temp), runner=fake_runner)) as client:
                job = client.post("/videos", data={"camera": "A"}, files={"file": ("a.mp4", b"12")}).json()["id"]
                for _ in range(100):
                    status = client.get(f"/jobs/{job}").json()["status"]
                    if status == "done":
                        break
                    time.sleep(0.05)
                self.assertEqual(status, "done")


if __name__ == "__main__":
    unittest.main()
