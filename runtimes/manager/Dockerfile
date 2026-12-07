# Runtime "manager" : daemon Multica + Hermes (image officielle Nous Research)
# Hermes est lancé par le daemon (`hermes acp`), sans terminal ni exécution de code :
# voir hermes-config.yaml (platform_toolsets.acp / agent.disabled_toolsets).
ARG HERMES_VERSION=stable
FROM nousresearch/hermes-agent:${HERMES_VERSION}

ARG MULTICA_VERSION
USER root

# CLI/daemon Multica (même version que le serveur)
COPY install-multica-cli.sh /tmp/install-multica-cli.sh
RUN (command -v curl >/dev/null || (apt-get update && apt-get install -y --no-install-recommends curl ca-certificates && rm -rf /var/lib/apt/lists/*)) \
 && sh /tmp/install-multica-cli.sh "${MULTICA_VERSION}" && rm /tmp/install-multica-cli.sh

# MCP restreint "multica-manager" : seule voie d'action du Manager (créer/assigner/statut/commenter)
RUN python3 -m venv /opt/mkd/venv && /opt/mkd/venv/bin/pip install --no-cache-dir "mcp>=1.9,<2"
COPY manager/mcp_multica_manager.py /opt/mkd/mcp_multica_manager.py
COPY manager/hermes-config.yaml     /opt/mkd/hermes-config.yaml
COPY manager/pre-start.sh           /opt/mkd/pre-start.sh
COPY entrypoint.sh                  /opt/mkd/entrypoint.sh

# Utilisateur non-root dédié
RUN useradd --create-home --home-dir /home/agent --uid 10001 --shell /bin/sh agent \
 && mkdir -p /home/agent/.multica && chown -R agent:agent /home/agent \
 && mkdir -p /opt/data && chown -R agent:agent /opt/data /home/agent \
 && chmod 0755 /opt/mkd/*.sh

ENV HOME=/home/agent \
    HERMES_HOME=/opt/data \
    PATH="/opt/hermes/.venv/bin:/opt/hermes/bin:/usr/local/bin:${PATH}"
USER agent
WORKDIR /home/agent
ENTRYPOINT ["/opt/mkd/entrypoint.sh"]
