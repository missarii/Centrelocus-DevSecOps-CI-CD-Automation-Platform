# Pipeline architecture
Stages: validate, build, quality, security, test, package, container-security, infrastructure, deploy-staging, verify, deploy-production, rollback (.gitlab-ci.yml includes templates/*).
Tool versions are pinned in templates. Scanner failures fail the job: there are no `allow_failure: true` or `|| true` fallbacks in templates/ (verified by grep).
