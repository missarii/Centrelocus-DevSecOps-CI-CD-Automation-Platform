# Dependency scanning
pip-audit against the locked environment (requirements.txt / poetry export); Trivy also scans dependencies inside images. Never fabricate CVE ids: findings come only from real scanner output ingested via the API.
