terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
}

# Every resource gets this tag, so it is easy to find in the console
provider "aws" {
  region = "eu-north-1"

  default_tags {
    tags = { Project = "phisheye" }
  }
}
