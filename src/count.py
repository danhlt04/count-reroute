"""Buổi 2: đếm xe đi qua một vạch, theo loại xe và theo chiều."""

from collections import Counter


def _side(a, b, p):
    """>= 0 nếu p nằm phía dưới đường thẳng a-b (a bên trái b, trục y hướng xuống)."""
    return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])


def direction_names(a, b):
    """Tên hiển thị cho hai chiều "xuống"/"lên". Vạch dựng đứng thì xe qua vạch là sang trái/phải."""
    if abs(b[0] - a[0]) >= abs(b[1] - a[1]):
        return {"xuống": "xuống", "lên": "lên"}
    left, right = ("xuống", "lên") if b[1] > a[1] else ("lên", "xuống")
    return {left: "sang trái", right: "sang phải"}


def count_crossings(frames, a, b):
    """Đếm mỗi ID một lần khi nó cắt đoạn thẳng a-b.

    Loại xe là nhãn xuất hiện nhiều nhất của ID đó (model hay đổi nhãn giữa các khung).

    frames: mỗi khung là list [id, loại, x, y, ...]. Trả về {"xuống": Counter, "lên": Counter}.
    """
    result = {"xuống": Counter(), "lên": Counter()}
    last = {}
    counted = {}  # id -> chiều
    kinds = {}
    for frame in frames:
        for i, kind, x, y, *_ in frame:
            kinds.setdefault(i, Counter())[kind] += 1
            prev, cur = last.get(i), (x, y)
            last[i] = cur
            if prev is None or i in counted:
                continue
            below_before, below_now = _side(a, b, prev) >= 0, _side(a, b, cur) >= 0
            # Đổi phía so với vạch, và đường đi phải cắt đúng đoạn vạch chứ không phải phần kéo dài.
            if below_before != below_now and _side(prev, cur, a) * _side(prev, cur, b) <= 0:
                counted[i] = "xuống" if below_now else "lên"
    for i, direction in counted.items():
        result[direction][kinds[i].most_common(1)[0][0]] += 1
    return result
