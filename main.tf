terraform {
  required_providers {
    aws = {
      source = "hashicorp/aws"
    }
  }
}

# Configure the AWS Provider
provider "aws" {
  region = var.aws_region
}

# Fetch the EC2 Instance Connect IP range
data "aws_ip_ranges" "ec2_instance_connect" {
  services = ["EC2_INSTANCE_CONNECT"]
  regions  = [var.aws_region]
}

# Fetch the latest Ubuntu 26.04 LTS AMI from Canonical
data "aws_ssm_parameter" "ubuntu_ami" {
  name = "/aws/service/canonical/ubuntu/server/26.04/stable/current/amd64/hvm/ebs-gp3/ami-id"
}

# Create a Security Group to allow HTTP (80) and SSH (22) traffic
resource "aws_security_group" "server_sg" {
  name        = "server-allow-http"
  description = "Allow inbound HTTP and SSH traffic"

  ingress {
    description = "HTTP traffic"
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  ingress {
    description = "SSH traffic"
    from_port   = 22
    to_port     = 22
    protocol    = "tcp"
    cidr_blocks = data.aws_ip_ranges.ec2_instance_connect.cidr_blocks
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_instance" "server" {
  ami           = data.aws_ssm_parameter.ubuntu_ami.value
  instance_type = var.instance_type

  vpc_security_group_ids = [
    aws_security_group.server_sg.id
  ]

  user_data = templatefile("${path.module}/user_data.tpl", {
    app_port = var.app_port
  })

  tags = {
    Name = var.instance_name
  }

  lifecycle {
    ignore_changes = [ami, user_data]
  }
}

data "aws_db_instance" "rds_database" {
  db_instance_identifier = "database-1"
}

#Allow EC2 to connect to PostgreSQL on RDS
resource "aws_vpc_security_group_ingress_rule" "rds_from_ec2" {

  security_group_id = data.aws_db_instance.rds_database.vpc_security_groups[0]

  referenced_security_group_id = aws_security_group.server_sg.id

  ip_protocol = "tcp"
  from_port   = 5432
  to_port     = 5432

  description = "Allow PostgreSQL connections from ReactionLab EC2"
}


# Creates an elastic IP address and associates it with the backend server
resource "aws_eip" "server_eip" {
  instance = aws_instance.server.id
  domain   = "vpc"
}

# Output the public IP address
output "public_ip" {
  value       = "http://${aws_eip.server_eip.public_ip}:${var.app_port}/"
  description = "The public IP of your application"
}
