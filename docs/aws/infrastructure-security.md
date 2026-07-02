# AWS infrastructure security
Separate accounts (or strictly isolated environments) per stage, IAM least privilege, private subnets for tasks/DB (assign_public_ip=false in module), encrypted storage, CloudWatch centralized logs, secrets only via Secrets Manager valueFrom (module secret_arns). Production changes require the manual terraform_apply + approved release.
