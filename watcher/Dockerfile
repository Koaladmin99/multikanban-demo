FROM python:3.12-slim
ARG MULTICA_VERSION
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates \
 && rm -rf /var/lib/apt/lists/*
COPY runtimes/install-multica-cli.sh /tmp/install-multica-cli.sh
RUN sh /tmp/install-multica-cli.sh "${MULTICA_VERSION}" && rm /tmp/install-multica-cli.sh \
 && useradd --create-home --home-dir /home/watcher --uid 10001 watcher \
 && mkdir -p /home/watcher/.multica && chown -R watcher:watcher /home/watcher
COPY watcher/watcher.py /opt/watcher/watcher.py
ENV HOME=/home/watcher
USER watcher
CMD ["python3", "-u", "/opt/watcher/watcher.py"]
