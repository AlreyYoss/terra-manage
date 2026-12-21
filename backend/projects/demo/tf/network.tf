resource "aws_vpc" "demo_vpc" {
  cidr_block           = "10.0.0.0/16"
  enable_dns_hostnames = true
  tags                 = { Name = "demo-vpc" }
}

resource "aws_subnet" "demo_subnet" {
  vpc_id                  = aws_vpc.demo_vpc.id
  cidr_block              = "10.0.0.0/24"
  map_public_ip_on_launch = false
  tags                    = { Name = "demo-subnet" }
}

resource "aws_security_group" "demo_sg" {
  name        = "demo-web-sg"
  description = "Web access for demo"
  vpc_id      = aws_vpc.demo_vpc.id
  tags        = { Name = "demo-web" }
}

resource "aws_vpc_security_group_ingress_rule" "demo_sg_ingress_rule_1" {
  ip_protocol       = "tcp"
  from_port         = 80
  to_port           = 80
  cidr_ipv4         = "10.0.0.0/16"
  security_group_id = aws_security_group.demo_sg.id
}

resource "aws_vpc_security_group_ingress_rule" "demo_sg_ingress_rule_2" {
  ip_protocol       = "tcp"
  from_port         = 443
  to_port           = 443
  cidr_ipv4         = "10.0.0.0/16"
  security_group_id = aws_security_group.demo_sg.id
}