# Terraform guide
Per environment: cp terraform.tfvars.example terraform.tfvars, fill real subnet/security-group ids and image_ref=repository@sha256:... (64-hex digest; variable validation rejects tags). Then init, plan (review plan.json in CI), manual apply of the saved plan. State must be remote, encrypted and locked.
