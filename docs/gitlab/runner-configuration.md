# Runner configuration
Use isolated GitLab runners (Docker executor). Docker-in-Docker jobs (templates/docker/) require a privileged DinD service on an isolated runner only; never run untrusted MR code on privileged production runners. Production deploy jobs must use protected environments and OIDC roles scoped per environment.
