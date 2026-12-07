FROM python:3.12-slim
ARG MULTICA_VERSION
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates \
 && rm -rf /var/lib/apt/lists/*
COPY runtimes/install-multica-cli.sh /tmp/install-multica-cli.sh
RUN sh /tmp/install-multica-cli.sh "${MULTICA_VERSION}" && rm /tmp/install-multica-cli.sh \
 && useradd --create-home --home-dir /home/bridge --uid 10001 bridge \
 && mkdir -p /home/bridge/.multica && chown -R bridge:bridge /home/bridge
COPY bridge/bridge.py /opt/bridge/bridge.py
ENV HOME=/home/bridge
USER bridge
CMD ["python3", "-u", "/opt/bridge/bridge.py"]
