# multica-init : initialisation automatisée (one-shot, ré-exécutable sans risque)
FROM python:3.12-slim
ARG MULTICA_VERSION
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates \
 && rm -rf /var/lib/apt/lists/*
COPY runtimes/install-multica-cli.sh /tmp/install-multica-cli.sh
RUN sh /tmp/install-multica-cli.sh "${MULTICA_VERSION}" && rm /tmp/install-multica-cli.sh
COPY init/init.py /opt/init/init.py
WORKDIR /opt/init
# root : doit pouvoir écrire ./data/secrets et donner les jetons à l'uid 10001 des runtimes
CMD ["python3", "-u", "/opt/init/init.py"]
