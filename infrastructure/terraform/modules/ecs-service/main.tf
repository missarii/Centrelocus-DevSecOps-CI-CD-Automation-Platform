terraform {
  required_version = ">= 1.6"
  required_providers {
    aws = { source = "hashicorp/aws", version = ">= 5.0" }
  }
}

resource "aws_ecs_cluster" "this" {
  name = var.name
  setting { name = "containerInsights" value = "enabled" }
  tags = var.tags
}

resource "aws_cloudwatch_log_group" "this" {
  name = "/ecs/${var.name}"
  retention_in_days = var.log_retention_days
  tags = var.tags
}

data "aws_iam_policy_document" "execution_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals { type = "Service" identifiers = ["ecs-tasks.amazonaws.com"] }
  }
}

resource "aws_iam_role" "execution" {
  name = "${var.name}-ecs-execution"
  assume_role_policy = data.aws_iam_policy_document.execution_assume.json
  tags = var.tags
}

resource "aws_iam_role_policy_attachment" "execution" {
  role = aws_iam_role.execution.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy"
}

resource "aws_iam_role_policy" "secrets" {
  count = length(var.secret_arns) > 0 ? 1 : 0
  name = "${var.name}-read-secrets"
  role = aws_iam_role.execution.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow"
      Action = ["secretsmanager:GetSecretValue"]
      Resource = values(var.secret_arns)
    }]
  })
}

resource "aws_ecs_task_definition" "this" {
  family = var.name
  network_mode = "awsvpc"
  requires_compatibilities = ["FARGATE"]
  cpu = var.cpu
  memory = var.memory
  execution_role_arn = aws_iam_role.execution.arn
  task_role_arn = var.task_role_arn
  container_definitions = jsonencode([{
    name = var.name
    image = var.image_ref
    essential = true
    portMappings = [{ containerPort = var.container_port, protocol = "tcp" }]
    environment = [for k, v in var.environment_variables : { name = k, value = v }]
    secrets = [for k, v in var.secret_arns : { name = k, valueFrom = v }]
    logConfiguration = {
      logDriver = "awslogs"
      options = {
        awslogs-group = aws_cloudwatch_log_group.this.name
        awslogs-region = data.aws_region.current.name
        awslogs-stream-prefix = "ecs"
      }
    }
  }])
  tags = var.tags
}

data "aws_region" "current" {}

resource "aws_ecs_service" "this" {
  name = var.name
  cluster = aws_ecs_cluster.this.id
  task_definition = aws_ecs_task_definition.this.arn
  launch_type = "FARGATE"
  desired_count = var.desired_count
  network_configuration {
    subnets = var.subnets
    security_groups = var.security_groups
    assign_public_ip = false
  }
  deployment_circuit_breaker { enable = true rollback = true }
  deployment_controller { type = "ECS" }
  tags = var.tags
}
