# Repository integration
Create project, connect repository (POST /api/v1/repositories/connect with GitLab project id/URL). Branches/commits/merge-requests are fetched live via backend/app/gitlab.py when GITLAB_TOKEN is set. Without a token the API returns an explicit error; no data is invented.
