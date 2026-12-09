FROM ghcr.io/home-assistant/base:3.24

WORKDIR /app
COPY requirements.txt /app/requirements.txt
RUN apk add --no-cache python3 py3-pip \
    && apk add --no-cache --virtual .build-deps build-base python3-dev \
    && python3 -m venv /opt/venv \
    && /opt/venv/bin/pip install --no-cache-dir -r /app/requirements.txt \
    && apk del .build-deps

ENV PATH="/opt/venv/bin:${PATH}"

COPY rootfs /

CMD ["/opt/venv/bin/python", "/app/main.py"]
