# Fill bucket/key with the org remote-state bucket (encryption + locking required) before init.
# Example:
# terraform {
#   backend "s3" {
#     bucket = "replace-with-centrelocus-tfstate"
#     key    = "securedevops/staging/terraform.tfstate"
#     region = "us-east-1"
#     encrypt = true
#     dynamodb_table = "replace-with-lock-table"
#   }
# }
