locals {
  zones = ["eu-north-1a", "eu-north-1b"]
}

resource "aws_vpc" "main" {
  cidr_block = "10.0.0.0/16"
  tags       = { Name = "phisheye-vpc" }
}

# --- Subnets: count = 2 creates one per zone ---

# Load balancer
resource "aws_subnet" "public" {
  count             = 2
  vpc_id            = aws_vpc.main.id
  availability_zone = local.zones[count.index]
  cidr_block        = "10.0.${count.index + 1}.0/24"
  tags              = { Name = "phisheye-public-${count.index + 1}" }
}

# Application servers
resource "aws_subnet" "app" {
  count             = 2
  vpc_id            = aws_vpc.main.id
  availability_zone = local.zones[count.index]
  cidr_block        = "10.0.${count.index + 11}.0/24"
  tags              = { Name = "phisheye-app-${count.index + 1}" }
}

# Database
resource "aws_subnet" "db" {
  count             = 2
  vpc_id            = aws_vpc.main.id
  availability_zone = local.zones[count.index]
  cidr_block        = "10.0.${count.index + 21}.0/24"
  tags              = { Name = "phisheye-db-${count.index + 1}" }
}

# --- Ways in and out ---

# The door between our network and the internet
resource "aws_internet_gateway" "main" {
  vpc_id = aws_vpc.main.id
  tags   = { Name = "phisheye-igw" }
}

resource "aws_eip" "nat" {
  domain = "vpc"
  tags   = { Name = "phisheye-nat-ip" }
}

# Lets the servers go out, but nobody can come in. Costs money per hour
resource "aws_nat_gateway" "main" {
  allocation_id = aws_eip.nat.id
  subnet_id     = aws_subnet.public[0].id
  tags          = { Name = "phisheye-nat" }
  depends_on    = [aws_internet_gateway.main]
}

# --- Route tables: where traffic goes. 0.0.0.0/0 means any address ---

resource "aws_route_table" "public" {
  vpc_id = aws_vpc.main.id
  tags   = { Name = "phisheye-public" }

  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.main.id
  }
}

resource "aws_route_table" "app" {
  vpc_id = aws_vpc.main.id
  tags   = { Name = "phisheye-app" }

  route {
    cidr_block     = "0.0.0.0/0"
    nat_gateway_id = aws_nat_gateway.main.id
  }
}

# No route to the internet at all
resource "aws_route_table" "db" {
  vpc_id = aws_vpc.main.id
  tags   = { Name = "phisheye-db" }
}

resource "aws_route_table_association" "public" {
  count          = 2
  subnet_id      = aws_subnet.public[count.index].id
  route_table_id = aws_route_table.public.id
}

resource "aws_route_table_association" "app" {
  count          = 2
  subnet_id      = aws_subnet.app[count.index].id
  route_table_id = aws_route_table.app.id
}

resource "aws_route_table_association" "db" {
  count          = 2
  subnet_id      = aws_subnet.db[count.index].id
  route_table_id = aws_route_table.db.id
}
