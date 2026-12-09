#!/usr/bin/env bash
# Делает файл подключения WireGuard к серверу ru-vpn (см. ru-vpn.sh).
# Через VPN идут ТОЛЬКО адреса налоговой и Госуслуг, остальной интернет (Claude, Telegram и т. д.) идёт как обычно.
# Запуск в Cloud Shell: bash ru-vpn-client.sh   Файл: ~/chuvstvuy-nalog.conf
set -euo pipefail
IP=$(yc compute instance get ru-vpn --format json | python3 -c 'import json,sys;print(json.load(sys.stdin)["network_interfaces"][0]["primary_v4_address"]["one_to_one_nat"]["address"])')
S="ssh -o StrictHostKeyChecking=no -o ConnectTimeout=8 vpn@$IP"
$S 'sudo bash -s' <<'EOS'
cd /etc/wireguard; umask 077
IF=$(ip route show default | awk '{print $5}' | head -1)
sed -i "s/-o  *-j MASQUERADE/-o $IF -j MASQUERADE/" wg0.conf
[ -s c.key ] || wg genkey > c.key
wg pubkey < c.key > c.pub
sed -i '/^\[Peer\]/,$d' wg0.conf
printf '\n[Peer]\nPublicKey = %s\nAllowedIPs = 10.66.0.2/32\n' "$(cat c.pub)" >> wg0.conf
systemctl restart wg-quick@wg0
systemctl is-active wg-quick@wg0
EOS
# налоговая (nalog.gov.ru, lkip2/lkfl2/service.nalog.ru) и Госуслуги, адреса на 09.12.2026
NETS="213.24.64.0/24, 195.208.66.0/24, 46.235.184.0/22, 212.193.155.0/24, 213.59.253.0/24, 213.59.254.0/24"
umask 077
printf '[Interface]\nPrivateKey = %s\nAddress = 10.66.0.2/32\n\n[Peer]\nPublicKey = %s\nEndpoint = %s:51820\nAllowedIPs = %s\nPersistentKeepalive = 25\n' \
  "$($S 'sudo cat /etc/wireguard/c.key')" "$($S 'sudo cat /etc/wireguard/s.pub')" "$IP" "$NETS" > ~/chuvstvuy-nalog.conf
echo "Готово: ~/chuvstvuy-nalog.conf ($(wc -l < ~/chuvstvuy-nalog.conf) строк). Сервер $IP"
