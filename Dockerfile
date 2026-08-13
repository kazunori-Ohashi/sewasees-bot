FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

RUN apt-get update \
    && apt-get install --no-install-recommends -y ca-certificates ffmpeg \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt ./
RUN python -m pip install --upgrade pip && python -m pip install -r requirements.txt

RUN groupadd --gid 10001 bot \
    && useradd --uid 10001 --gid bot --shell /usr/sbin/nologin --create-home bot \
    && mkdir -p /var/lib/sewasees-bot \
    && chown bot:bot /var/lib/sewasees-bot

COPY --chown=bot:bot . .

USER bot
ENV STATE_DIR=/var/lib/sewasees-bot
VOLUME ["/var/lib/sewasees-bot"]

STOPSIGNAL SIGTERM
CMD ["python", "tdd_bot.py"]
