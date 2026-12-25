# The zones the database may use. Amazon asks for at least two
resource "aws_db_subnet_group" "main" {
  name       = "phisheye-db"
  subnet_ids = aws_subnet.db[*].id
}

resource "aws_db_instance" "main" {
  identifier     = "phisheye"
  engine         = "postgres"
  engine_version = "18"
  instance_class = "db.t4g.micro"
  db_name        = "phisheye"

  allocated_storage = 20 # GB
  storage_type      = "gp3"
  storage_encrypted = true

  # Amazon creates the password and keeps it in Secrets Manager
  username                    = "phisheye"
  manage_master_user_password = true

  db_subnet_group_name   = aws_db_subnet_group.main.name
  vpc_security_group_ids = [aws_security_group.db.id]
  publicly_accessible    = false

  multi_az                = false # true adds a standby copy in the second zone
  backup_retention_period = 1     # days

  # destroy deletes the data too. In production: false, with deletion protection
  skip_final_snapshot = true
}

# The servers need these two. The second is where the password is, not the password
output "db_address" {
  value = aws_db_instance.main.address
}

output "db_secret_arn" {
  value = aws_db_instance.main.master_user_secret[0].secret_arn
}
