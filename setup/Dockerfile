# Étape préliminaire : assistant de configuration (interface web sur http://127.0.0.1:8765).
# Contient le CLI Claude Code uniquement pour la connexion OAuth d'un abonnement Claude (claude setup-token).
FROM node:22-bookworm-slim
ARG CLAUDE_CODE_VERSION=latest
RUN apt-get update && apt-get install -y --no-install-recommends python3 ca-certificates \
 && rm -rf /var/lib/apt/lists/* \
 && npm install -g "@anthropic-ai/claude-code@${CLAUDE_CODE_VERSION}" && npm cache clean --force
COPY scripts/setup.py /opt/setup/setup.py
ENV SETUP_IN_CONTAINER=1 \
    SETUP_ROOT=/work \
    DISABLE_AUTOUPDATER=1 \
    DISABLE_TELEMETRY=1
EXPOSE 8765
CMD ["python3", "-u", "/opt/setup/setup.py"]
