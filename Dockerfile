# Bản chạy bằng CPU. Chạy: docker compose up --build
FROM python:3.14-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1 \
    YOLO_CONFIG_DIR=/app/.ultralytics YOLO_AUTOINSTALL=false MPLCONFIGDIR=/tmp/mpl

RUN apt-get update \
    && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 libsm6 libxext6 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
RUN pip install torch==2.14.1 torchvision==0.29.1 --index-url https://download.pytorch.org/whl/cpu
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY LICENSE .
COPY .streamlit/config.toml .streamlit/config.toml
COPY src/ src/

# Tải sẵn bản đồ và model lúc build; tắt gửi số liệu của Ultralytics.
RUN python src/get_map.py \
    && python -c "from ultralytics import YOLO, settings; settings.update(sync=False); YOLO('yolo26n.pt')" \
    && useradd --create-home app \
    && mkdir -p runs videos .tmp .cache .ultralytics \
    && chown -R app runs videos .tmp .cache .ultralytics
USER app

EXPOSE 8501 8000
# 0.0.0.0 là bên trong container; compose.yaml chỉ mở cổng ra 127.0.0.1 của máy.
CMD ["streamlit", "run", "src/app.py", "--server.address=0.0.0.0", "--server.port=8501"]
