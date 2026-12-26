# The role that the servers get instead of a stored key
resource "aws_iam_role" "app" {
  name = "phisheye-app"

  # Only EC2 servers may take this role
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = "sts:AssumeRole"
      Principal = { Service = "ec2.amazonaws.com" }
    }]
  })
}

# Read the database password, and no other secret
resource "aws_iam_role_policy" "read_db_password" {
  name = "read-db-password"
  role = aws_iam_role.app.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = "secretsmanager:GetSecretValue"
      Resource = aws_db_instance.main.master_user_secret[0].secret_arn
    }]
  })
}

# Write to our log group, and nothing else. No reading and no deleting
resource "aws_iam_role_policy" "write_logs" {
  name = "write-logs"
  role = aws_iam_role.app.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["logs:CreateLogStream", "logs:PutLogEvents"]
      Resource = "${aws_cloudwatch_log_group.app.arn}:*"
    }]
  })
}

# Pull images from our private registry
resource "aws_iam_role_policy_attachment" "pull_image" {
  role       = aws_iam_role.app.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonEC2ContainerRegistryPullOnly"
}

# Lets us open a terminal on a server through AWS, with no open port
resource "aws_iam_role_policy_attachment" "terminal" {
  role       = aws_iam_role.app.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

# The wrapper that connects a role to a server
resource "aws_iam_instance_profile" "app" {
  name = "phisheye-app"
  role = aws_iam_role.app.name
}
