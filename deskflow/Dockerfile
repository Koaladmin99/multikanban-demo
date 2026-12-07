# DeskFlow : outil de ticketing FICTIF de la démo (interface web + API à clés limitées)
FROM python:3.12-slim
RUN pip install --no-cache-dir "fastapi==0.115.*" "uvicorn[standard]==0.32.*" "python-multipart==0.0.*" \
 && useradd --create-home --uid 10002 deskflow && mkdir -p /data && chown deskflow /data
COPY app.py /opt/deskflow/app.py
USER deskflow
WORKDIR /opt/deskflow
EXPOSE 8080
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080", "--proxy-headers"]
