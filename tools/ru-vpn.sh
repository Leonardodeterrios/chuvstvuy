#!/usr/bin/env bash
# VPN с российским адресом в Яндекс Облаке (WireGuard) для входа на nalog.gov.ru из-за границы.
# Запуск в Cloud Shell: bash ru-vpn.sh        Удалить потом: yc compute instance delete ru-vpn
# Ключи создаются на самой машине, в репозиторий ничего не попадает. Файл для подключения: ~/chuvstvuy-vpn.conf
set -euo pipefail
NAME=ru-vpn
ZONE=ru-central1-a
[ -f ~/.ssh/id_ed25519 ] || ssh-keygen -t ed25519 -N "" -f ~/.ssh/id_ed25519 -q

SUBNET=$(yc vpc subnet list --format json | python3 -c 'import json,sys
s=[x for x in json.load(sys.stdin) if x["zone_id"]=="ru-central1-a"]
print(s[0]["id"] if s else "")')
if [ -z "$SUBNET" ]; then
  yc vpc network get vpn-net >/dev/null 2>&1 || yc vpc network create --name vpn-net >/dev/null
  SUBNET=$(yc vpc subnet create --name vpn-a --zone $ZONE --network-name vpn-net --range 10.128.0.0/24 --format json | python3 -c 'import json,sys;print(json.load(sys.stdin)["id"])')
fi

cat > /tmp/vpn-init.yaml <<EOF
#cloud-config
users:
  - name: vpn
    groups: sudo
    shell: /bin/bash
    sudo: 'ALL=(ALL) NOPASSWD:ALL'
    ssh_authorized_keys:
      - $(cat ~/.ssh/id_ed25519.pub)
packages: [wireguard, iptables]
runcmd:
  - sysctl -w net.ipv4.ip_forward=1
  - echo net.ipv4.ip_forward=1 > /etc/sysctl.d/99-wg.conf
  - cd /etc/wireguard && umask 077 && wg genkey | tee s.key | wg pubkey > s.pub && wg genkey | tee c.key | wg pubkey > c.pub
  - IF=\$(ip route show default | awk '{print \$5}'); printf "[Interface]\nAddress = 10.66.0.1/24\nListenPort = 51820\nPrivateKey = %s\nPostUp = iptables -t nat -A POSTROUTING -o \$IF -j MASQUERADE\nPostDown = iptables -t nat -D POSTROUTING -o \$IF -j MASQUERADE\n\n[Peer]\nPublicKey = %s\nAllowedIPs = 10.66.0.2/32\n" "\$(cat /etc/wireguard/s.key)" "\$(cat /etc/wireguard/c.pub)" > /etc/wireguard/wg0.conf
  - systemctl enable --now wg-quick@wg0
EOF

if ! yc compute instance get $NAME >/dev/null 2>&1; then
  yc compute instance create --name $NAME --zone $ZONE --platform standard-v3 --cores 2 --core-fraction 20 --memory 1 \
    --create-boot-disk image-folder-id=standard-images,image-family=ubuntu-2204-lts,size=10 \
    --network-interface subnet-id=$SUBNET,nat-ip-version=ipv4 \
    --metadata-from-file user-data=/tmp/vpn-init.yaml >/dev/null
fi
IP=$(yc compute instance get $NAME --format json | python3 -c 'import json,sys;print(json.load(sys.stdin)["network_interfaces"][0]["primary_v4_address"]["one_to_one_nat"]["address"])')
echo "Адрес VPN: $IP. Жду, пока машина настроится (до 3 минут)..."
for i in $(seq 1 36); do
  if ssh -o StrictHostKeyChecking=no -o ConnectTimeout=5 vpn@$IP "sudo test -f /etc/wireguard/s.pub && systemctl is-active wg-quick@wg0" >/dev/null 2>&1; then break; fi
  sleep 5
done
ssh -o StrictHostKeyChecking=no vpn@$IP "sudo sh -c 'printf \"[Interface]\nPrivateKey = %s\nAddress = 10.66.0.2/32\nDNS = 77.88.8.8\n\n[Peer]\nPublicKey = %s\nEndpoint = $IP:51820\nAllowedIPs = 0.0.0.0/0\nPersistentKeepalive = 25\n\" \"\$(cat /etc/wireguard/c.key)\" \"\$(cat /etc/wireguard/s.pub)\"'" > ~/chuvstvuy-vpn.conf
echo "Готово. Файл для WireGuard: ~/chuvstvuy-vpn.conf (скачайте его через меню Cloud Shell)."
