#!/bin/bash
# Two homes with a router each and the internet between them, all on this computer. Needs root.
#
#   networks.sh up          Home a and home b use the same private addresses. A relay runs at
#                           http://203.0.113.1:3340 (program in RELAY, by default iroh-relay).
#   networks.sh in a|b COMMAND…   runs a command in that home
#   networks.sh wire a|b off|on   pulls the cable between the router and the internet, or puts it back
#   networks.sh slow a|b 'delay 300ms 100ms loss 10%'   a bad connection, or '' for a good one again
#   networks.sh relay off|on      the relay itself
#   networks.sh down
set -euo pipefail
here=/tmp/cheese-networks
relay_on() {
  mkdir -p $here
  printf 'enable_quic_addr_discovery = false\nhttp_bind_addr = "203.0.113.1:3340"\nenable_metrics = false\n' > $here/relay.toml
  ip netns exec inet "${RELAY:-iroh-relay}" --dev --config-path $here/relay.toml > $here/relay.log 2>&1 &
  echo $! > $here/relay.pid
  for _ in $(seq 50); do ip netns exec inet bash -c '</dev/tcp/203.0.113.1/3340' 2>/dev/null && return; sleep 0.1; done
  cat $here/relay.log; exit 1
}
case "$1" in
  up)
    "$0" down
    for one in inet router-a router-b home-a home-b; do ip netns add $one; ip -n $one link set lo up; done
    ip -n inet link add net type bridge; ip -n inet link set net up; ip -n inet addr add 203.0.113.1/24 dev net
    for h in a b; do
      [ $h = a ] && outside=203.0.113.10 || outside=203.0.113.20
      ip link add wan-$h netns router-$h type veth peer name to-$h netns inet
      ip -n inet link set to-$h master net up
      ip -n router-$h addr add $outside/24 dev wan-$h; ip -n router-$h link set wan-$h up
      ip link add lan-$h netns router-$h type veth peer name eth0 netns home-$h
      ip -n router-$h addr add 192.168.1.1/24 dev lan-$h; ip -n router-$h link set lan-$h up
      ip -n home-$h addr add 192.168.1.10/24 dev eth0; ip -n home-$h link set eth0 up
      ip -n home-$h route add default via 192.168.1.1
      ip netns exec router-$h sysctl -qw net.ipv4.ip_forward=1
      ip netns exec router-$h iptables -t nat -A POSTROUTING -o wan-$h -j MASQUERADE --random-fully
      ip netns exec router-$h iptables -P FORWARD DROP
      ip netns exec router-$h iptables -A FORWARD -i lan-$h -j ACCEPT
      ip netns exec router-$h iptables -A FORWARD -m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT
    done
    relay_on ;;
  in) home=$2; shift 2; exec ip netns exec "home-$home" "$@" ;;
  wire) state=up; [ "$3" = off ] && state=down; ip -n "router-$2" link set "wan-$2" $state ;;
  slow) ip netns exec "router-$2" tc qdisc del dev "wan-$2" root 2>/dev/null || true
    # shellcheck disable=SC2086
    [ -z "$3" ] || ip netns exec "router-$2" tc qdisc add dev "wan-$2" root netem $3 ;;
  relay) if [ "$2" = off ]; then kill "$(cat $here/relay.pid)"; else relay_on; fi ;;
  down)
    [ ! -f $here/relay.pid ] || kill "$(cat $here/relay.pid)" 2>/dev/null || true
    rm -rf $here
    for one in inet router-a router-b home-a home-b; do ip netns del $one 2>/dev/null || true; done ;;
esac
