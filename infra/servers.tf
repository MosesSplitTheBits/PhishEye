# The newest Amazon Linux, for the ARM processor of t4g
data "aws_ssm_parameter" "amazon_linux" {
  name = "/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-arm64"
}

# Our image. If it wasn't pushed yet, plan stops here with an error
data "aws_ecr_image" "app" {
  repository_name = "phisheye"
  image_tag       = var.image_tag
}

# What a new server looks like
resource "aws_launch_template" "app" {
  name                   = "phisheye-app"
  image_id               = data.aws_ssm_parameter.amazon_linux.insecure_value
  instance_type          = "t4g.micro"
  vpc_security_group_ids = [aws_security_group.app.id]

  iam_instance_profile {
    arn = aws_iam_instance_profile.app.arn
  }

  # Runs once, when the server starts
  user_data = base64encode(templatefile("start.sh", {
    image      = data.aws_ecr_image.app.image_uri
    db_host    = aws_db_instance.main.address
    secret_arn = aws_db_instance.main.master_user_secret[0].secret_arn
    log_group  = aws_cloudwatch_log_group.app.name
  }))

  # Only the server itself can use its role, not the container
  metadata_options {
    http_tokens                 = "required"
    http_put_response_hop_limit = 1
  }

  # CPU numbers every minute instead of every 5
  monitoring {
    enabled = true
  }

  # Full speed from the first second. Long heavy load costs a little extra
  credit_specification {
    cpu_credits = "unlimited"
  }

  tag_specifications {
    resource_type = "instance"
    tags          = { Name = "phisheye-app", Project = "phisheye" }
  }
}

# Keeps two servers alive, one per zone, and replaces one that fails
resource "aws_autoscaling_group" "app" {
  name                = "phisheye-app"
  min_size            = 2
  max_size            = 2
  vpc_zone_identifier = aws_subnet.app[*].id
  target_group_arns   = [aws_lb_target_group.app.arn]

  # Trust the load balancer's check, but give a new server 5 minutes to start
  health_check_type         = "ELB"
  health_check_grace_period = 300

  # apply ends only when both servers answer
  wait_for_elb_capacity = 2

  launch_template {
    id      = aws_launch_template.app.id
    version = aws_launch_template.app.latest_version
  }

  # A new image version replaces the servers one at a time
  instance_refresh {
    strategy = "Rolling"
    preferences {
      min_healthy_percentage = 50
    }
  }

  # Servers need the way out and their permissions from the first second
  depends_on = [
    aws_route_table_association.app,
    aws_iam_role_policy.read_db_password,
    aws_iam_role_policy.write_logs,
    aws_iam_role_policy_attachment.pull_image,
  ]
}
