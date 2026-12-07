# Gabarit : __DESKFLOW_KEY__ est remplacé au démarrage par la clé « alertmanager » (portée alerts:ingest seule).
route:
  receiver: deskflow
  group_by: [alertname, instance]
  group_wait: 10s
  group_interval: 1m
  repeat_interval: 4h
receivers:
  - name: deskflow
    webhook_configs:
      - url: http://deskflow:8080/api/alertmanager
        send_resolved: true
        http_config:
          authorization:
            type: Bearer
            credentials: "__DESKFLOW_KEY__"
