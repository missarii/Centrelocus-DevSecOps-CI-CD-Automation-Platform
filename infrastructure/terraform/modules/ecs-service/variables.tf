variable "name" { type = string }
variable "image_ref" {
  type = string
  description = "Immutable image reference repository@sha256:<digest>. Mutable tags are rejected."
  validation {
    condition = can(regex("^.+:sha256:[0-9a-f]{64}$", var.image_ref))
    error_message = "image_ref must be repository@sha256:<64-hex-digest>."
  }
}
variable "container_port" { type = number default = 80 }
variable "cpu" { type = string default = "256" }
variable "memory" { type = string default = "512" }
variable "desired_count" { type = number default = 2 }
variable "subnets" { type = list(string) }
variable "security_groups" { type = list(string) }
variable "environment_variables" { type = map(string) default = {} }
variable "secret_arns" { type = map(string) default = {} description = "Map of env var name to Secrets Manager ARN (valueFrom). Never plaintext secrets." }
variable "log_retention_days" { type = number default = 30 }
variable "task_role_arn" { type = string default = null }
variable "enable_alb" { type = bool default = false }
variable "vpc_id" { type = string default = null }
variable "health_check_path" { type = string default = "/" }
variable "tags" { type = map(string) default = {} }
