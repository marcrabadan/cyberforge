# Dependencies declared inside a module are imported with the module prefix,
# for example module.network.terraform_data.private_subnet.

resource "terraform_data" "vpc" {
  input = "shop-vpc"
}

resource "terraform_data" "private_subnet" {
  input      = "private-subnet"
  depends_on = [terraform_data.vpc]
}

resource "terraform_data" "nat_gateway" {
  input      = "nat-gateway"
  depends_on = [terraform_data.private_subnet]
}
