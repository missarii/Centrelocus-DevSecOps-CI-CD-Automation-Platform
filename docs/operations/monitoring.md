# Monitoring
Dashboard aggregates real pipeline/deployment records (success rate, durations, findings, blocked releases) from PostgreSQL. Runtime logs: CloudWatch for ECS tasks (module log group /ecs/<name>), structured app logs otherwise. Prometheus/Grafana/OpenTelemetry are future integrations behind adapters.
