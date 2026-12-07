# shopapp : serveur supervisé de la démo (métriques + pannes déclenchables)
FROM python:3.12-slim
RUN pip install --no-cache-dir "prometheus-client==0.21.*" && useradd --create-home --uid 10004 shop
COPY app.py /opt/shop/app.py
USER shop
EXPOSE 8081
CMD ["python", "-u", "/opt/shop/app.py"]
