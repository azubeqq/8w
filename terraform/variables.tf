# variables.tf
# Переменные Terraform — все значения удобно менять в terraform.tfvars

variable "region" {
  description = "AWS region to deploy"
  type        = string
  default     = "eu-central-1"
}

variable "access_key" {
  description = "AWS access key account to deploy"
  type        = string
  default     = "none"
}

variable "secret_key" {
  description = "AWS secret key account to deploy"
  type        = string
  default     = "none"
}

variable "app_instance_type" {
  description = "EC2 instance type"
  type        = string
  default     = "t3.micro"
}

variable "mon_instance_type" {
  description = "EC2 instance type"
  type        = string
  default     = "t3.micro"
}

variable "sg_name" {
  description = "Tag Name for Security Group"
  type        = string
  default     = "default"
}

variable "app_host_name" {
  description = "Tag Name for APP Host"
  type        = string
  default     = "default"
}

variable "monitoring_host_name" {
  description = "Tag Name for Monitoring Host"
  type        = string
  default     = "default"
}

variable "volume_size" {
  description = "Volume size for EC2 disk"
  type        = number
  default     = 8
}

variable "volume_type" {
  description = "Volume type for EC2 disk"
  type        = string
  default     = "gp3"
}

# SSH key info (must be provided by you)
variable "key_name" {
  description = "Existing AWS keypair name (must exist in your account)"
  type        = string
}

#variable "app_ports" {
#  description = "List of Ports to open for server"
#  type        = list
#  default     = ["22", "80"]
#}

#variable "mon_ports" {
#  description = "List of Ports to open for server"
#  type        = list
#  default     = ["22", "3000", "9090", "9093"]
#}

#variable "ami_id" {
#  description = "AMI to use for the EC2 instance (Ubuntu/AMIs etc.)"
#  type        = string
#  default     = "ami-0a5b0d219e493191b" # <- пример, замените на актуальную для вашего региона
#}

#variable "public_key_path" {
#  description = "Path to public key file to upload to AWS (used to create key pair if needed)"
#  type        = string
#}