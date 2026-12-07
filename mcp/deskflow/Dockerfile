# MCP « deskflow » (streamable HTTP) : http://mcp-deskflow:8080/mcp
FROM python:3.12-slim
RUN pip install --no-cache-dir "mcp>=1.12,<2" && useradd --create-home --uid 10003 mcp
COPY server.py /opt/mcp/server.py
USER mcp
EXPOSE 8080
CMD ["python", "-u", "/opt/mcp/server.py"]
