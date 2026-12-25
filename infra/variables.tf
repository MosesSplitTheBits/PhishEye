variable "allowed_ips" {
  description = "Who may open the site. Set in terraform.tfvars, which stays out of Git"
  type        = list(string)
}

variable "image_tag" {
  description = "Which version of the container the servers run"
  type        = string
  default     = "v1"
}
