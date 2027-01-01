#!/bin/bash
# cut.sh off|on : takes the network away from cheese on a machine of GitHub and gives it back. The
# machine itself has to keep its own connection, so only what cheese uses for a game is blocked: UDP,
# and the relays of iroh.
set -euo pipefail
relays() {
  python3 - <<'PYTHON'
import socket
found = set()
for host in ("use1-1", "usw1-1", "euc1-1", "aps1-1"):
    try:
        found |= {one[4][0] for one in socket.getaddrinfo(f"{host}.relay.n0.iroh.link", 443)}
    except OSError:
        pass
print(*sorted(found))
PYTHON
}
case "$(uname -s)-$1" in
  Linux-off)
    for table in iptables ip6tables; do
      sudo $table -N cheese
      sudo $table -A cheese -p udp ! --dport 53 -j DROP
      sudo $table -I OUTPUT ! -o lo -j cheese
    done
    for one in $(relays); do
      case $one in *:*) table=ip6tables ;; *) table=iptables ;; esac
      sudo $table -A cheese -d "$one" -j DROP
    done ;;
  Linux-on)
    for table in iptables ip6tables; do
      sudo $table -D OUTPUT ! -o lo -j cheese; sudo $table -F cheese; sudo $table -X cheese
    done ;;
  Darwin-off)
    { echo "pass all no state"
      echo "block drop out quick on ! lo0 proto udp from any to any port != 53"
      for one in $(relays); do echo "block drop out quick from any to $one"; done; } > /tmp/cheese.pf
    sudo pfctl -q -f /tmp/cheese.pf -E 2>/dev/null ;;
  Darwin-on) sudo pfctl -q -d 2>/dev/null ;;
  *-off) powershell -NoProfile -Command "Set-NetFirewallProfile -All -Enabled True; New-NetFirewallRule -DisplayName cheese-cut -Direction Outbound -Action Block -Program '$(cygpath -w "$PWD/app/cheese/app/cheese.exe")' | Out-Null; New-NetFirewallRule -DisplayName cheese-cut -Direction Inbound -Action Block -Program '$(cygpath -w "$PWD/app/cheese/app/cheese.exe")' | Out-Null" ;;
  *-on) powershell -NoProfile -Command "Remove-NetFirewallRule -DisplayName cheese-cut" ;;
esac
