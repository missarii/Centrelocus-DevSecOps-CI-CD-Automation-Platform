# Webhook configuration
GitLab project webhook URL: https://<host>/api/v1/webhooks/gitlab , Secret token = GITLAB_WEBHOOK_TOKEN, events: Push, Merge request, Pipeline, Job, Tag push, Deployment.
Processing is idempotent: a fingerprint of the event is stored; replays return the existing record without duplicating pipelines.
