# Load balancer: only the allowed addresses, port 80 only
resource "aws_security_group" "alb" {
  name        = "phisheye-alb"
  description = "Load balancer"
  vpc_id      = aws_vpc.main.id

  ingress {
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = var.allowed_ips
  }

  egress {
    from_port   = 8000
    to_port     = 8000
    protocol    = "tcp"
    cidr_blocks = aws_subnet.app[*].cidr_block
  }
}

# Servers: only the load balancer can reach them. No SSH port
resource "aws_security_group" "app" {
  name        = "phisheye-app"
  description = "Application servers"
  vpc_id      = aws_vpc.main.id

  ingress {
    from_port       = 8000
    to_port         = 8000
    protocol        = "tcp"
    security_groups = [aws_security_group.alb.id]
  }

  # HTTPS: downloads and AWS services
  egress {
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  # Database, inside our network only
  egress {
    from_port   = 5432
    to_port     = 5432
    protocol    = "tcp"
    cidr_blocks = aws_subnet.db[*].cidr_block
  }
}

# Database: only the servers can reach it, and it never goes out
resource "aws_security_group" "db" {
  name        = "phisheye-db"
  description = "Database"
  vpc_id      = aws_vpc.main.id

  ingress {
    from_port       = 5432
    to_port         = 5432
    protocol        = "tcp"
    security_groups = [aws_security_group.app.id]
  }
}
