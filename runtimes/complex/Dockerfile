# Runtime "complex" : daemon Multica + moteur d'agent selon le fournisseur choisi
#   - Anthropic           → Claude Code (règles « managed » : managed-settings.json)
#   - Gemini, OpenAI, OpenRouter → OpenCode (permissions : opencode.json, MCP déclarés)
# Les deux CLI sont installés ; multica-init crée l'agent sur le bon moteur (COMPLEX_PROVIDER).
# Seul runtime relié au réseau des outils (MCP).
FROM node:22-bookworm-slim

ARG MULTICA_VERSION
ARG CLAUDE_CODE_VERSION=latest
ARG OPENCODE_VERSION=latest

RUN apt-get update && apt-get install -y --no-install-recommends \
      curl ca-certificates git jq ripgrep \
 && rm -rf /var/lib/apt/lists/*

COPY install-multica-cli.sh /tmp/install-multica-cli.sh
RUN sh /tmp/install-multica-cli.sh "${MULTICA_VERSION}" && rm /tmp/install-multica-cli.sh

RUN npm install -g "@anthropic-ai/claude-code@${CLAUDE_CODE_VERSION}" "opencode-ai@${OPENCODE_VERSION}" \
 && npm cache clean --force

# Niveau 2 (prévention) : règles des deux moteurs
COPY complex/managed-settings.json /etc/claude-code/managed-settings.json
COPY complex/opencode.json /opt/mkd/opencode.json
COPY entrypoint.sh /opt/mkd/entrypoint.sh

# Claude Code refuse bypassPermissions en root : utilisateur dédié
RUN useradd --create-home --home-dir /home/agent --uid 10001 --shell /bin/sh agent \
 && mkdir -p /home/agent/.multica && chown -R agent:agent /home/agent \
 && chmod 0644 /etc/claude-code/managed-settings.json /opt/mkd/opencode.json \
 && chmod 0755 /opt/mkd/entrypoint.sh

ENV HOME=/home/agent \
    OPENCODE_CONFIG=/opt/mkd/opencode.json \
    OPENCODE_DISABLE_AUTOUPDATE=1 \
    OPENCODE_DISABLE_SHARE=1
USER agent
WORKDIR /home/agent
ENTRYPOINT ["/opt/mkd/entrypoint.sh"]
