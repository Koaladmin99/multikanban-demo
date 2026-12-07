# Runtime "complex" : daemon Multica + Claude Code (Anthropic)
# Seul runtime relié au réseau des outils (MCP). Les MCP viennent de la bibliothèque
# du workspace Multica ; le daemon lance Claude Code avec --strict-mcp-config.
FROM node:22-bookworm-slim

ARG MULTICA_VERSION
ARG CLAUDE_CODE_VERSION=latest

RUN apt-get update && apt-get install -y --no-install-recommends \
      curl ca-certificates git jq ripgrep \
 && rm -rf /var/lib/apt/lists/*

COPY install-multica-cli.sh /tmp/install-multica-cli.sh
RUN sh /tmp/install-multica-cli.sh "${MULTICA_VERSION}" && rm /tmp/install-multica-cli.sh

RUN npm install -g "@anthropic-ai/claude-code@${CLAUDE_CODE_VERSION}" && npm cache clean --force

# Niveau 2 (prévention) : paramètres "managed" = priorité maximale, non surchargeables
COPY complex/managed-settings.json /etc/claude-code/managed-settings.json
COPY entrypoint.sh /opt/mkd/entrypoint.sh

# Claude Code refuse bypassPermissions en root : utilisateur dédié
RUN useradd --create-home --home-dir /home/agent --uid 10001 --shell /bin/sh agent \
 && mkdir -p /home/agent/.multica && chown -R agent:agent /home/agent \
 && chmod 0644 /etc/claude-code/managed-settings.json && chmod 0755 /opt/mkd/entrypoint.sh

ENV HOME=/home/agent
USER agent
WORKDIR /home/agent
ENTRYPOINT ["/opt/mkd/entrypoint.sh"]
