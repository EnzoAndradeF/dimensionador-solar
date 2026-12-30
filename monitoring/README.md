# Lab local de monitoramento

Este diretório é um laboratório separado. Ele **não** altera o
`docker-compose.yml` principal e não deve ser exposto publicamente.

Guia completo: [`../docs/monitoring.md`](../docs/monitoring.md).

```bash
cp monitoring/.env.example monitoring/.env
# Edite monitoring/.env e troque as senhas.
docker compose --env-file monitoring/.env \
  -f monitoring/docker-compose.monitoring.yml up -d
```

Acessos locais:

- Zabbix: <http://127.0.0.1:8080>
- Grafana: <http://127.0.0.1:3000>
