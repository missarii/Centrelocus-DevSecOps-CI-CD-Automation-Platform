"""GitLab REST adapter. Uses configured token only server-side. Raises on HTTP error — never fabricates results."""
import os, requests

class GitLabError(Exception): pass

class GitLabClient:
    def __init__(self, base_url=None, token=None):
        self.base = (base_url or os.getenv("GITLAB_API_URL", "https://gitlab.com/api/v4")).rstrip("/")
        self.token = token or os.getenv("GITLAB_TOKEN", "")
    def _get(self, path, params=None):
        if not self.token: raise GitLabError("GITLAB_TOKEN is not configured")
        r = requests.get(self.base + path, headers={"PRIVATE-TOKEN": self.token}, params=params or {}, timeout=15)
        if r.status_code >= 400: raise GitLabError(f"GitLab API {r.status_code}: {r.text[:300]}")
        return r.json()
    def get_project(self, gid): return self._get(f"/projects/{gid}")
    def list_branches(self, gid): return self._get(f"/projects/{gid}/repository/branches")
    def list_commits(self, gid, ref="main"): return self._get(f"/projects/{gid}/repository/commits", {"ref_name": ref})
    def list_merge_requests(self, gid): return self._get(f"/projects/{gid}/merge_requests", {"state": "opened"})
    def list_pipelines(self, gid): return self._get(f"/projects/{gid}/pipelines")
    def trigger_pipeline(self, gid, ref):
        if not self.token: raise GitLabError("GITLAB_TOKEN is not configured")
        r = requests.post(self.base + f"/projects/{gid}/pipeline", headers={"PRIVATE-TOKEN": self.token}, data={"ref": ref}, timeout=15)
        if r.status_code >= 400: raise GitLabError(f"GitLab API {r.status_code}: {r.text[:300]}")
        return r.json()
    def retry_pipeline(self, gid, pid):
        if not self.token: raise GitLabError("GITLAB_TOKEN is not configured")
        r = requests.post(self.base + f"/projects/{gid}/pipelines/{pid}/retry", headers={"PRIVATE-TOKEN": self.token}, timeout=15)
        if r.status_code >= 400: raise GitLabError(f"GitLab API {r.status_code}: {r.text[:300]}")
        return r.json()
    def cancel_pipeline(self, gid, pid):
        if not self.token: raise GitLabError("GITLAB_TOKEN is not configured")
        r = requests.post(self.base + f"/projects/{gid}/pipelines/{pid}/cancel", headers={"PRIVATE-TOKEN": self.token}, timeout=15)
        if r.status_code >= 400: raise GitLabError(f"GitLab API {r.status_code}: {r.text[:300]}")
        return r.json()
    def pipeline_jobs(self, gid, pid): return self._get(f"/projects/{gid}/pipelines/{pid}/jobs")
