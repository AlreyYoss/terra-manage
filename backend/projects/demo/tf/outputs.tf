output "vpc_demo_vpc_id" {
  value       = aws_vpc.demo_vpc.id
  description = "ID of the VPC."
}

output "vpc_demo_vpc_cidr_block" {
  value       = aws_vpc.demo_vpc.cidr_block
  description = "CIDR block of the VPC."
}

output "subnet_demo_subnet_id" {
  value       = aws_subnet.demo_subnet.id
  description = "ID of the subnet."
}

output "security_group_demo_sg_id" {
  value       = aws_security_group.demo_sg.id
  description = "ID of the security group."
}

output "instance_demo_web_id" {
  value       = aws_instance.demo_web.id
  description = "ID of the instance."
}

output "instance_demo_web_public_ip" {
  value       = aws_instance.demo_web.public_ip
  description = "Public IP of the instance, if any."
}

output "instance_demo_web_private_ip" {
  value       = aws_instance.demo_web.private_ip
  description = "Private IP of the instance."
}