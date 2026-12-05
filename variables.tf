variable "aws_region" {
  description = "Primary AWS region"
  type        = string
  default     = "us-east-1"
}

variable "instance_name" {
  description = "Value of the EC2 instance's Name tag"
  type        = string
  default     = "sandbox"
}

variable "instance_type" {
  description = "The EC2 instance's type"
  type        = string
  default     = "t2.micro" # Standard free tier type
}

variable "app_port" {
  description = "The HTTP binding port"
  type        = number
  default     = 80
}
