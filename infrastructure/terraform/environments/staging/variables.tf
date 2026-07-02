variable "aws_region" { type = string default = "us-east-1" }
variable "image_ref" { type = string description = "repository@sha256:<digest> from the approved pipeline (see templates/docker/build.yml IMAGE_REF)." }
variable "subnets" { type = list(string) }
variable "security_groups" { type = list(string) }
variable "desired_count" { type = number default = 2 }
