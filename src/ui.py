"""Phần dùng chung của giao diện: bảng báo mức giao thông và câu giải thích vì sao ra mức đó."""

import statistics

import streamlit as st

LEVELS = ("vắng", "đông", "kẹt")

STYLE = """<style>
.dx-board h3 { margin: 0 0 .5rem; padding: 0; }
.dx-scale { display: grid; grid-template-columns: repeat(3, 1fr); gap: 4px; max-width: 34rem; }
.dx-scale span { padding: .6rem .25rem; text-align: center; font-weight: 700; font-size: 1.5rem;
    border: 2px solid #c5ccd3; color: #5b6570; border-radius: 4px; }
.dx-scale .on-vắng { background: #17743a; border-color: #17743a; color: #fff; }
.dx-scale .on-đông { background: #f2b705; border-color: #f2b705; color: #16202a; }
.dx-scale .on-kẹt { background: #b3261e; border-color: #b3261e; color: #fff; }
.dx-board p { margin: .5rem 0 0; }
</style>"""


def reason(level, count, speed, busy, slow):
    """Một câu nói vì sao ra mức này, theo đúng luật trong level.analyze."""
    seen = f"Trung bình {count:.1f} xe trong khung"
    if level == "vắng":
        return f"{seen}, ít hơn ngưỡng {busy} xe."
    if speed is None:
        return f"{seen} (từ {busy} xe là đông), chưa đo được tốc độ."
    if level == "kẹt":
        return f"{seen} (từ {busy} xe là đông) và tốc độ {speed:.2f}, chậm hơn ngưỡng {slow:g}."
    return f"{seen} (từ {busy} xe là đông) nhưng tốc độ {speed:.2f}, chưa chậm hơn ngưỡng kẹt {slow:g}."


def summary(windows, level):
    """Số xe và tốc độ tiêu biểu của những đoạn có đúng mức `level`."""
    same = [w for w in windows if w["level"] == level]
    speeds = [w["speed"] for w in same if w["speed"] is not None]
    return (statistics.fmean(w["count"] for w in same),
            statistics.median(speeds) if speeds else None)


def board(title, level, why):
    """Thang ba mức, mức hiện tại được tô màu. title và why do chương trình tạo, không lấy từ người dùng."""
    scale = "".join(f'<span class="{"on-" + name if name == level else ""}">{name.upper()}</span>'
                    for name in LEVELS)
    st.html(f'{STYLE}<div class="dx-board"><h3>{title}</h3>'
            f'<div class="dx-scale" aria-hidden="true">{scale}</div><p>{why}</p></div>')
