resource "aws_lb" "main" {
  name                       = "phisheye"
  load_balancer_type         = "application"
  subnets                    = aws_subnet.public[*].id
  security_groups            = [aws_security_group.alb.id]
  drop_invalid_header_fields = true
  depends_on                 = [aws_internet_gateway.main]
}

# The group of servers that gets the traffic
resource "aws_lb_target_group" "app" {
  name                 = "phisheye-app"
  vpc_id               = aws_vpc.main.id
  port                 = 8000
  protocol             = "HTTP"
  deregistration_delay = 30 # seconds to finish open requests before a server leaves

  # Two failed checks, 10 seconds apart, take a server out
  health_check {
    path                = "/health"
    interval            = 10
    timeout             = 5
    healthy_threshold   = 2
    unhealthy_threshold = 2
  }
}

resource "aws_lb_listener" "http" {
  load_balancer_arn = aws_lb.main.arn
  port              = 80
  protocol          = "HTTP"

  default_action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.app.arn
  }
}

output "site_url" {
  value = "http://${aws_lb.main.dns_name}"
}
