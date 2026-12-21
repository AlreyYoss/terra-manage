resource "aws_instance" "demo_web" {
  ami                         = data.aws_ami.demo_ami.id
  instance_type               = "t3.micro"
  subnet_id                   = aws_subnet.demo_subnet.id
  vpc_security_group_ids      = [aws_security_group.demo_sg.id]
  associate_public_ip_address = false
  tags                        = { Name = "demo-web" }
}