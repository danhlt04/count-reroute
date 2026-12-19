"""Kiểm trên trình duyệt thật (Edge). Chạy: python tests/e2e.py

Tự mở web ở cổng 8599, bấm như người dùng, chụp ảnh vào .tmp/ rồi tắt web.
Cần runs/a40-bytetrack.*, videos/a40.webm, maps/nhatrang.graphml và model yolo26n.pt.
"""

import os
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import cv2
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
URL = "http://localhost:8599"


def wait_server():
    for _ in range(60):
        try:
            urllib.request.urlopen(URL + "/_stcore/health", timeout=1)
            return
        except OSError:
            time.sleep(0.5)
    raise SystemExit("Web không lên sau 30 giây")


def settle(page, element):
    """Đợi phần tử đứng yên: phần trên còn đang tải thì bản đồ bị đẩy đi, bấm sẽ trượt."""
    last = None
    for _ in range(30):
        box = element.bounding_box()
        if box == last:
            return box
        last = box
        page.wait_for_timeout(1500)
    raise SystemExit("Trang không đứng yên")


def make_clip(path):
    """Cắt 15 khung đầu của video A40 để thử tải lên cho nhanh."""
    cap = cv2.VideoCapture(str(ROOT / "videos" / "a40.webm"))
    frames = [f for ok, f in (cap.read() for _ in range(15)) if ok]
    cap.release()
    h, w = frames[0].shape[:2]
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 25, (w, h))
    for f in frames:
        writer.write(f)
    writer.release()


def check_example(page):
    page.goto(URL)
    page.get_by_role("button", name="Xem ví dụ đường né").click()
    expect(page.get_by_text("(đổi đường)")).to_be_visible(timeout=60000)
    expect(page.get_by_text("Đường né tránh hẳn")).to_be_visible()
    print("OK  một nút ra ví dụ đường né:", page.get_by_text("Đường né tránh hẳn").inner_text())
    frame = page.frame_locator('iframe[title*="st_folium"]')
    expect(frame.locator('path[stroke="red"]').first).to_be_attached(timeout=30000)
    page.wait_for_timeout(3000)
    page.screenshot(path=ROOT / ".tmp" / "e2e-vi-du.png", full_page=True)


def check_upload(page):
    clip, broken = ROOT / ".tmp" / "e2e-upload.mp4", ROOT / ".tmp" / "e2e-hong.mp4"
    make_clip(clip)
    broken.write_bytes(b"day khong phai video")
    picker = page.locator('[data-testid="stFileUploader"] input[type="file"]')
    button = page.get_by_role("button", name="Xử lý video")
    try:
        page.goto(URL)
        picker.set_input_files(clip)
        button.click()
        video = page.locator('[data-testid="stSelectbox"]').first.locator("input")
        expect(video).to_have_value(re.compile("e2e-upload-"), timeout=180000)
        result = next((ROOT / "runs").glob("e2e-upload-*.json"))
        first = result.stat().st_mtime_ns
        print("OK  tải video mới lên, xử lý xong và tự mở kết quả")
        page.goto(URL)
        picker.set_input_files(clip)
        button.click()
        expect(page.get_by_text("Video này đã xử lý rồi")).to_be_visible(timeout=60000)
        if result.stat().st_mtime_ns != first:
            raise AssertionError("Tải lại mà vẫn ghi đè kết quả cũ")
        print("OK  tải lại đúng video đó: mở kết quả cũ, không xử lý lại")
        page.goto(URL)
        picker.set_input_files(broken)
        button.click()
        expect(page.get_by_text("Không xử lý được video")).to_be_visible(timeout=120000)
        expect(page.locator('[data-testid="stException"]')).to_have_count(0)
        print("OK  file hỏng: báo lỗi gọn, web không sập")
    finally:
        # Chỉ xoá những file do chính bài kiểm này tạo ra.
        for folder in ("runs", "videos/uploads"):
            for f in (ROOT / folder).glob("e2e-*"):
                f.unlink(missing_ok=True)
        clip.unlink(missing_ok=True)
        broken.unlink(missing_ok=True)


def check_live(page):
    """Dùng file video làm "camera" để không mở webcam thật khi kiểm."""
    page.goto(URL)
    page.get_by_text("Camera trực tiếp", exact=True).click()
    source = page.get_by_role("textbox", name="Nguồn camera")
    source.fill(str(ROOT / "videos" / "a40.webm"))
    source.press("Enter")
    page.get_by_text("Bật camera", exact=True).click()
    heading = page.get_by_role("heading", name=re.compile("xe trong khung"))
    expect(heading).to_be_visible(timeout=60000)
    first = heading.inner_text()
    print("OK  camera trực tiếp:", first)
    expect(heading).not_to_have_text(first, timeout=30000)
    print("OK  số liệu tự cập nhật")
    expect(page.get_by_role("cell", name="cam-truc-tiep")).to_be_visible(timeout=30000)
    print("OK  mức của camera tự ghi lên bản đồ")
    page.screenshot(path=ROOT / ".tmp" / "e2e-camera.png")
    page.get_by_text("Bật camera", exact=True).click()
    expect(heading).to_have_count(0, timeout=30000)
    expect(page.locator('[data-testid="stException"]')).to_have_count(0)
    print("OK  tắt camera, không lỗi")


def check(page):
    errors = page.locator('[data-testid="stException"]')
    page.goto(URL)
    page.locator('[data-testid="stSelectbox"]').first.click()
    page.get_by_role("option", name="a40-bytetrack").click()
    heading = page.get_by_role("heading", name="Mức giao thông:")
    expect(heading).to_contain_text("ĐÔNG", timeout=60000)
    print("OK  A40 cả khung hình: ĐÔNG")

    # Khoanh một vùng nhỏ trên trời: không có xe nên phải ra VẮNG.
    image = page.frame_locator('iframe[title*="image_coordinates"]').locator("img")
    for n, (x, y) in enumerate([(0.3, 0.1), (0.5, 0.1), (0.4, 0.25)], 1):
        box = image.bounding_box()
        image.click(position={"x": box["width"] * x, "y": box["height"] * y})
        expect(page.get_by_role("button", name=f"Xoá vùng đo ({n} điểm)")).to_be_visible(timeout=30000)
    expect(heading).to_contain_text("VẮNG", timeout=30000)
    page.screenshot(path=ROOT / ".tmp" / "e2e-vung-do.png")
    print("OK  bấm 3 điểm lên ảnh: chỉ tính trong vùng, ra VẮNG")
    page.get_by_role("button", name="Xoá vùng đo (3 điểm)").click()
    expect(heading).to_contain_text("ĐÔNG", timeout=30000)
    print("OK  xoá vùng đo: về ĐÔNG")

    # Lưu mức của video đang xem thành một camera, rồi đặt nó lên bản đồ.
    page.get_by_label("Tên camera của video đang xem").fill("e2e-cam")
    page.get_by_label("Tên camera của video đang xem").press("Enter")
    page.get_by_role("button", name="Lưu mức ĐÔNG cho camera này").click()
    expect(page.get_by_text("Đã lưu camera e2e-cam")).to_be_visible(timeout=30000)
    print("OK  lưu mức của video vào database")
    # Bản đồ: nhấp đặt xuất phát, đích, đoạn kẹt.
    frame = page.frame_locator('iframe[title*="st_folium"]')
    map_box = frame.locator("#map_div")
    map_box.wait_for(timeout=60000)
    settle(page, map_box)
    frame.locator(".leaflet-control-zoom-in").click()
    page.wait_for_timeout(1000)
    for n, (name, x, y) in enumerate([("Điểm xuất phát", 0.45, 0.35), ("Điểm đích", 0.55, 0.65),
                                      ("Vị trí camera", 0.5, 0.5)], 1):
        page.get_by_text(name, exact=True).click()
        box = settle(page, map_box)
        map_box.click(position={"x": box["width"] * x, "y": box["height"] * y})
        expect(frame.locator(".awesome-marker:not(.awesome-marker-shadow)")).to_have_count(n, timeout=30000)
        print(f"OK  nhấp bản đồ đặt: {name}")
    result = page.get_by_text("Có tính kẹt:")
    expect(result).to_be_visible(timeout=30000)
    print("OK  ", result.inner_text())
    # Câu chữ đúng chưa đủ: đường đi và đoạn kẹt phải thật sự được vẽ lên bản đồ.
    expect(frame.locator('path[stroke="blue"]')).to_have_count(1, timeout=30000)
    expect(frame.locator('path[stroke="gray"]')).to_have_count(1)
    expect(frame.locator('path[stroke="orange"]').first).to_be_attached()
    print("OK  bản đồ vẽ đủ: đường thường, đường né, đoạn kẹt")
    time.sleep(3)
    page.screenshot(path=ROOT / ".tmp" / "e2e-ban-do.png")
    zoom = map_box.evaluate("() => window.map.getZoom()")
    if zoom != 14:
        raise AssertionError(f"Bấm bản đồ làm mất mức zoom: đang {zoom}, phải là 14")
    print("OK  bấm bản đồ vẫn giữ mức zoom")
    expect(errors).to_have_count(0)
    print("OK  không có lỗi trên trang")
    check_example(page)
    check_upload(page)
    check_live(page)


def main():
    (ROOT / ".tmp").mkdir(exist_ok=True)
    os.environ["TMP"] = os.environ["TEMP"] = str(ROOT / ".tmp")  # hồ sơ trình duyệt tạm nằm trong project
    database = ROOT / ".tmp" / "e2e.db"  # không đụng database thật
    database.unlink(missing_ok=True)
    os.environ["DEMXE_DB"] = str(database)
    server = subprocess.Popen([sys.executable, "-m", "streamlit", "run", "src/app.py", "--server.port", "8599",
                               "--server.headless", "true"], cwd=ROOT, stdout=subprocess.DEVNULL)
    try:
        wait_server()
        with sync_playwright() as p:
            browser = p.chromium.launch(channel="msedge")
            try:
                check(browser.new_page(viewport={"width": 1300, "height": 2600}))
            finally:
                browser.close()
    finally:
        server.terminate()


if __name__ == "__main__":
    main()
