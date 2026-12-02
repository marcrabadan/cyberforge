# Example Terraform configuration for the CyberForge IaC import.
# It uses the built-in terraform_data resource so a plan needs no cloud credentials or
# provider downloads. Real configurations would use provider resources such as aws_lb or
# aws_db_instance; the import works the same way on their addresses.
#
# CyberForge imports managed resource addresses from the plan and creates dependencies only
# from explicit depends_on lists. Implicit references inside expressions are not imported.

terraform {
  required_version = ">= 1.4"
}

module "network" {
  source = "./modules/network"
}

resource "terraform_data" "database" {
  input = "orders-db"
}

resource "terraform_data" "cache" {
  input = "orders-cache"
}

resource "terraform_data" "orders_api" {
  input      = "orders-api"
  depends_on = [terraform_data.database, terraform_data.cache]
}

resource "terraform_data" "web" {
  input      = "storefront"
  depends_on = [terraform_data.orders_api]
}

resource "terraform_data" "load_balancer" {
  input      = "public-lb"
  depends_on = [terraform_data.web]
}
