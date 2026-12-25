# The private store for our container images. It has its own folder, so
# deleting the servers in the evening doesn't delete the image.
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
}

provider "aws" {
  region = "eu-north-1"

  default_tags {
    tags = { Project = "phisheye" }
  }
}

resource "aws_ecr_repository" "main" {
  name                 = "phisheye"
  image_tag_mutability = "IMMUTABLE" # v1 always stays the same image
  force_delete         = true

  # Looks for known security holes in every new image
  image_scanning_configuration {
    scan_on_push = true
  }
}

output "repository_url" {
  value = aws_ecr_repository.main.repository_url
}
