#!/usr/bin/env bash
set -Eeuo pipefail

if [[ ${EUID} -ne 0 ]]; then
  echo "Run this script with sudo." >&2
  exit 1
fi

source /etc/os-release
if [[ ${ID} != "ubuntu" || ${VERSION_CODENAME:-} != "noble" ]]; then
  echo "This script expects Ubuntu 24.04 (noble); found ${PRETTY_NAME}." >&2
  exit 1
fi

install_user=${SUDO_USER:-kaz}
if ! id "${install_user}" >/dev/null 2>&1; then
  echo "Target user ${install_user} does not exist." >&2
  exit 1
fi

apt-get update
apt-get install -y ca-certificates curl

install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
chmod a+r /etc/apt/keyrings/docker.asc

architecture=$(dpkg --print-architecture)
cat >/etc/apt/sources.list.d/docker.sources <<EOF
Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: ${VERSION_CODENAME}
Components: stable
Architectures: ${architecture}
Signed-By: /etc/apt/keyrings/docker.asc
EOF

apt-get update
apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
systemctl enable --now docker
usermod -aG docker "${install_user}"

docker run --rm hello-world
docker --version
docker compose version
systemctl --no-pager --full status docker | sed -n '1,12p'

echo
echo "Docker was installed. Start a new SSH session before using Docker as ${install_user}."
