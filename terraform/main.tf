# main.tf
# Основные ресурсы: VPC, subnet, gateway, route table + assosiations, 2x security group, 2x EC2 instance.
# Inventory file для Ansible будет записан в ../ansible/inventory.ini через provisioner.

data "aws_ami" "latest_amazon_linux_2023" {
  owners      = ["amazon"]
  most_recent = true
  filter {
    name   = "name"
    values = ["al2023-ami-2023*-x86_64"]
  }
}

#VPC
resource "aws_vpc" "my1_vpc" {
  cidr_block = "10.0.0.0/16"  # приватная сеть 10.0.0.0 - 10.0.255.255 (65,536 IP адресов)
  
  tags = {
    Name = "my1-VPC"
  }
}

#VPC Subnet
resource "aws_subnet" "my1_subnet" {
  vpc_id     = aws_vpc.my1_vpc.id
  cidr_block = "10.0.1.0/24"  # Часть VPC 10.0.1.0 - 10.0.1.255 (256 IP адресов)
  
  map_public_ip_on_launch = true  # Даёт публичный IP

  tags = {
    Name = "my1-public-subnet"
  }
}

#VPC Internet Gsteway
resource "aws_internet_gateway" "my1_gw" {
  vpc_id = aws_vpc.my1_vpc.id

  tags = {
    Name = "my1-IGW"
  }  
}

#VPC Route Table
resource "aws_route_table" "my1_rt" {
  vpc_id = aws_vpc.my1_vpc.id

  route {
    cidr_block = "0.0.0.0/0"         # Весь интернет
    gateway_id = aws_internet_gateway.my1_gw.id  # → через IGW
  }

    tags = {
    Name = "my1-RT"
  }
}

#VPC Route Table Associations
resource "aws_route_table_association" "my1rta" {
  subnet_id      = aws_subnet.my1_subnet.id
  route_table_id = aws_route_table.my1_rt.id
}

# ========================================
# SECURITY GROUPS (без правил)
# ========================================

resource "aws_security_group" "app_sg" {
  name        = "app-server-sg"
  description = "Security group for application server"
  vpc_id      = aws_vpc.my1_vpc.id

  # Egress (исходящий трафик) - разрешаем всё
  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = {
    Name = "app-server-sg"
  }
}

resource "aws_security_group" "monitoring_sg" {
  name        = "monitoring-server-sg"
  description = "Security group for monitoring server"
  vpc_id      = aws_vpc.my1_vpc.id

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = {
    Name = "monitoring-server-sg"
  }
}

# ========================================
# LOCALS - Описание всех правил
# ========================================

locals {
  # Порты для SSH и UI (доступ только с твоего IP)
  my_ip = "0.0.0.0/0"  # Замени на свой IP
  
  # Правила: Monitoring → App (Prometheus scraping)
  monitoring_to_app_rules = {
    flask_metrics = {
      port        = 5000
      description = "Flask metrics endpoint"
    }
    node_exporter = {
      port        = 9100
      description = "Node Exporter metrics"
    }
    postgres_exporter = {
      port        = 9187
      description = "Postgres Exporter metrics"
    }
    cadvisor = {
      port        = 8080
      description = "cAdvisor container metrics"
    }
    docker_metrics = {
      port        = 9323
      description = "Docker Engine metrics"
    }
  }
  
  # Правила: App → Monitoring (Promtail → Loki)
  app_to_monitoring_rules = {
    loki = {
      port        = 3100
      description = "Loki log ingestion"
    }
  }
  
  # Правила для доступа с твоего IP
  my_ip_to_app = {
    ssh = {
      port        = 22
      description = "SSH access"
    }
    http = {
      port        = 5000
      description = "access to Flask app"
    }
  }
  
  my_ip_to_monitoring = {
    ssh = {
      port        = 22
      description = "SSH access"
    }
    prometheus = {
      port        = 9090
      description = "Prometheus UI"
    }
    grafana = {
      port        = 3000
      description = "Grafana UI"
    }
    alertmanager = {
      port        = 9093
      description = "Alertmanager UI"
    }
  }
}

# ========================================
# SECURITY GROUP RULES (через for_each)
# ========================================

# Monitoring → App (Prometheus scraping exporters)
resource "aws_security_group_rule" "monitoring_to_app" {
  for_each = local.monitoring_to_app_rules

  type                     = "ingress"
  from_port                = each.value.port
  to_port                  = each.value.port
  protocol                 = "tcp"
  description              = each.value.description
  security_group_id        = aws_security_group.app_sg.id
  source_security_group_id = aws_security_group.monitoring_sg.id
}

# App → Monitoring (Promtail отправляет логи в Loki)
resource "aws_security_group_rule" "app_to_monitoring" {
  for_each = local.app_to_monitoring_rules

  type                     = "ingress"
  from_port                = each.value.port
  to_port                  = each.value.port
  protocol                 = "tcp"
  description              = each.value.description
  security_group_id        = aws_security_group.monitoring_sg.id
  source_security_group_id = aws_security_group.app_sg.id
}

# Твой IP → App Server (SSH, HTTP)
resource "aws_security_group_rule" "my_ip_to_app" {
  for_each = local.my_ip_to_app

  type              = "ingress"
  from_port         = each.value.port
  to_port           = each.value.port
  protocol          = "tcp"
  description       = each.value.description
  security_group_id = aws_security_group.app_sg.id
  cidr_blocks       = [local.my_ip]
}

# Твой IP → Monitoring Server (SSH, UI)
resource "aws_security_group_rule" "my_ip_to_monitoring" {
  for_each = local.my_ip_to_monitoring

  type              = "ingress"
  from_port         = each.value.port
  to_port           = each.value.port
  protocol          = "tcp"
  description       = each.value.description
  security_group_id = aws_security_group.monitoring_sg.id
  cidr_blocks       = [local.my_ip]
}

# APP + DB Instance
resource "aws_instance" "app_server" {
  ami                    = data.aws_ami.latest_amazon_linux_2023.id
  instance_type          = var.app_instance_type
  key_name               = var.key_name
  vpc_security_group_ids = [aws_security_group.app_sg.id]
  subnet_id              = aws_subnet.my1_subnet.id

# Увеличиваем размер диска, т.к. будут Docker образы
  root_block_device {
    volume_size = var.volume_size  # GB (дефолт 8GB может быть мало)
    volume_type = var.volume_type  # Современный тип диска
  }

  tags = {
    Name = var.app_host_name
    Environment = "my10"
    Role = "application"
  }
}

# Monitoring Instance
resource "aws_instance" "monitoring_server" {
  ami                    = data.aws_ami.latest_amazon_linux_2023.id
  instance_type          = var.mon_instance_type
  key_name               = var.key_name
  vpc_security_group_ids = [aws_security_group.monitoring_sg.id]
  subnet_id              = aws_subnet.my1_subnet.id

  root_block_device {
    volume_size = var.volume_size  # GB (дефолт 8GB может быть мало)
    volume_type = var.volume_type  # Современный тип диска
  }

  tags = {
    Name = var.monitoring_host_name
    Environment = "my10"
    Role = "monitoring"
  }
}

locals {
  ansible_inventory = templatefile("${path.module}/templates/inventory.tpl", {
    app_public_ip        = aws_instance.app_server.public_ip
    app_private_ip       = aws_instance.app_server.private_ip
    monitoring_public_ip = aws_instance.monitoring_server.public_ip
    monitoring_private_ip = aws_instance.monitoring_server.private_ip
    key_name             = var.key_name
  })
}

resource "local_file" "inventory" {
  content  = local.ansible_inventory
  filename = "${path.module}/../ansible/inventory/hosts.yml"
}
