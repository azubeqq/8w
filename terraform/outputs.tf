# outputs.tf

output "public_ip_app_host" {
  value = aws_instance.app_server.public_ip
}

output "public_ip_monitoring_host" {
  value = aws_instance.monitoring_server.public_ip
}

output "private_ip_app_host" {
  value = aws_instance.app_server.private_ip
}

output "private_ip_monitoring_host" {
  value = aws_instance.monitoring_server.private_ip
}

# SSH команда для подключения
output "ssh_command_app_host" {
  description = "Команда для SSH подключения к инстансу"
  value       = "ssh -i ~/.ssh/${var.key_name}.pem ec2-user@${aws_instance.app_server.public_ip}"
}

output "ssh_command_monitoring_host" {
  description = "Команда для SSH подключения к инстансу"
  value       = "ssh -i ~/.ssh/${var.key_name}.pem ec2-user@${aws_instance.monitoring_server.public_ip}"
}