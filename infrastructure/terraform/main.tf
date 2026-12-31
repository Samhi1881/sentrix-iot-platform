# Standalone example: runs a VictoriaMetrics container through Terraform.
terraform {
  required_providers {
    docker = { source = "kreuzwerker/docker", version = "~> 3.0" }
  }
}
provider "docker" {}

resource "docker_image" "vm" {
  name = "victoriametrics/victoria-metrics:latest"
}
resource "docker_volume" "vm" {
  name = "sentrix-tf-metrics"
}
resource "docker_container" "vm" {
  name  = "sentrix-tf-victoriametrics"
  image = docker_image.vm.image_id
  ports {
    internal = 8428
    external = 18428
    ip       = "127.0.0.1"
  }
  volumes {
    volume_name    = docker_volume.vm.name
    container_path = "/victoria-metrics-data"
  }
}

resource "docker_image" "extra" {
  for_each = local.services
  name     = each.value.image
}
resource "docker_container" "extra" {
  for_each = local.services
  name     = "sentrix-tf-${each.key}"
  image    = docker_image.extra[each.key].image_id
  ports {
    internal = each.value.internal
    external = each.value.external
    ip       = "127.0.0.1"
  }
}
locals {
  services = {
    alertmanager = { image = "prom/alertmanager:latest", internal = 9093, external = 19093 }
    grafana      = { image = "grafana/grafana:latest", internal = 3000, external = 13000 }
  }
}
