#!/usr/bin/env bash
set -euo pipefail

echo "Installing Charm-Crypto build dependencies..."
sudo apt-get update
sudo apt-get install -y \
  build-essential \
  m4 \
  git \
  libgmp-dev \
  libpbc-dev \
  libssl-dev \
  python3-dev \
  python3-pip

if [ ! -d /opt/charm ]; then
  sudo git clone --depth 1 https://github.com/JHUISI/charm.git /opt/charm
fi

cd /opt/charm
sudo ./configure.sh
sudo make -j"$(nproc)"
sudo make install
sudo ldconfig

echo "Charm-Crypto installed. Set CPABE_BACKEND=charm when starting the service."

