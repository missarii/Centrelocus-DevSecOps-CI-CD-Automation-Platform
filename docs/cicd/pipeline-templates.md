# Pipeline templates
templates/python/ build+quality (ruff/mypy)+security (semgrep/bandit/pip-audit/gitleaks)+test (pytest/cov/junit).
templates/docker/ build (pushes digest, writes image.env dotenv IMAGE_DIGEST/IMAGE_REF, saves tar) + scan (Trivy CRITICAL/HIGH blocks, CycloneDX SBOM).
templates/terraform/ validate (fmt/init -backend=false/validate) + security (Checkov, Trivy config) + deploy (saved plan, manual apply of that exact plan).
templates/aws/ deploy-staging, deploy-production (manual, tag-only, needs docker_build+container_scan+terraform_apply), rollback (PREVIOUS_IMAGE_DIGEST).
Remove an include together with any needs: referencing its jobs.
