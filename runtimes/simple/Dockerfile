# Runtime "simple" : daemon Multica + OpenCode branché sur Ollama (auto-hébergé)
# Aucun accès internet (réseaux net_control + net_llm uniquement), aucun MCP.
FROM node:22-bookworm-slim

ARG MULTICA_VERSION
ARG OPENCODE_VERSION=latest
ARG SIMPLE_MODEL=qwen3:1.7b

RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates git ripgrep \
 && rm -rf /var/lib/apt/lists/*

COPY install-multica-cli.sh /tmp/install-multica-cli.sh
RUN sh /tmp/install-multica-cli.sh "${MULTICA_VERSION}" && rm /tmp/install-multica-cli.sh

RUN npm install -g "opencode-ai@${OPENCODE_VERSION}" && npm cache clean --force

RUN useradd --create-home --home-dir /home/agent --uid 10001 --shell /bin/sh agent
COPY simple/opencode.json /opt/mkd/opencode.json
COPY entrypoint.sh /opt/mkd/entrypoint.sh
RUN sed -i "s|__SIMPLE_MODEL__|${SIMPLE_MODEL}|g" /opt/mkd/opencode.json \
 && mkdir -p /home/agent/.multica && chown -R agent:agent /home/agent && chmod 0755 /opt/mkd/entrypoint.sh

ENV HOME=/home/agent \
    OPENCODE_CONFIG=/opt/mkd/opencode.json \
    OPENCODE_DISABLE_AUTOUPDATE=1 \
    OPENCODE_DISABLE_SHARE=1
USER agent
WORKDIR /home/agent

# Le runtime n'a pas internet : on pré-installe à la construction le provider
# "openai-compatible" qu'OpenCode télécharge sinon au premier appel.
RUN mkdir -p /tmp/warm && cd /tmp/warm && timeout 120 opencode models ollama >/dev/null 2>&1 || true

ENTRYPOINT ["/opt/mkd/entrypoint.sh"]
