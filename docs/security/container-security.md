# Container security
Trivy scans the built image (OS + app deps + secrets in layers + misconfig) with --exit-code 1 on CRITICAL,HIGH. Deployments use immutable digests (IMAGE_REF=repo@sha256:...); the gate blocks production for unscanned images.
