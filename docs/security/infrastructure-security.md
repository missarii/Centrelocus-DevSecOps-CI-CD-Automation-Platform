# Infrastructure security
Terraform is validated and scanned (Checkov + Trivy config) before any plan. Plan and apply are separate jobs; apply consumes the saved reviewed plan artifact only. No automatic apply from merge requests.
