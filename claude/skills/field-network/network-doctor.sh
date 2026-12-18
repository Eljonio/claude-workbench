#!/usr/bin/env bash
# network-doctor — quick on-site network diagnosis.
# Plug in the cable (or join the Wi-Fi) → one run → a verdict on where the problem is.
# Run:  sudo bash network-doctor.sh [interface]
#   without an argument it takes the interface of the default route.
# Needs: iproute2, ethtool, nmap, speedtest (optional), nmcli/iw (for Wi-Fi).
# Use only on networks you are authorized to work on: block 3 scans the local subnet and the router's ports.
set -uo pipefail

# ---- colours ----
R=$'\e[31m'; G=$'\e[32m'; Y=$'\e[33m'; B=$'\e[36m'; W=$'\e[1m'; N=$'\e[0m'
ok(){ echo "  ${G}✓${N} $*"; }
warn(){ echo "  ${Y}!${N} $*"; }
bad(){ echo "  ${R}✗${N} $*"; }
hd(){ echo; echo "${W}${B}=== $* ===${N}"; }

[ "$(id -u)" -ne 0 ] && echo "${Y}Tip: run with sudo, or the network and Wi-Fi scans will be incomplete.${N}"

# ---- choose the interface ----
IFACE="${1:-$(ip route show default 2>/dev/null | awk '/default/{print $5; exit}')}"
[ -z "${IFACE:-}" ] && IFACE="$(ip -br link | awk '$2=="UP"&&$1!="lo"{print $1; exit}')"
[ -z "${IFACE:-}" ] && { bad "No active interface found"; exit 1; }

VERDICT=""   # collects the verdict
add(){ VERDICT="${VERDICT}$1\n"; }

# ========== BLOCK 1: WHERE AM I ==========
hd "1. CONNECTION ($IFACE)"
TYPE="cable"; [ -d "/sys/class/net/$IFACE/wireless" ] && TYPE="Wi-Fi"
echo "  type: $TYPE"
if [ "$TYPE" = "cable" ]; then
  CARR=$(cat /sys/class/net/$IFACE/carrier 2>/dev/null)
  SPD=$(ethtool "$IFACE" 2>/dev/null | awk -F': ' '/Speed:/{print $2}')
  [ "$CARR" = "1" ] && ok "link up, speed $SPD" || bad "no link (cable/port)"
  [ "$SPD" = "100Mb/s" ] && warn "link is only 100 Mbit: a 2-pair cable or a FastEthernet port (ceiling ~95 Mbit)"
else
  iw dev "$IFACE" link 2>/dev/null | awk '/SSID/{s=$2} /signal/{sig=$2} /tx bitrate/{br=$3} END{if(s)print "  network: "s" | signal: "sig" dBm | rate: "br" Mbit"}'
fi
IP=$(ip -4 -br addr show "$IFACE" | awk '{print $3}')
GW=$(ip route show default dev "$IFACE" 2>/dev/null | awk '{print $3; exit}')
DNS=$(resolvectl dns "$IFACE" 2>/dev/null | awk '{$1="";print}' | xargs)
echo "  IP: ${IP:-none}   gateway: ${GW:-none}   DNS: ${DNS:-none}"
case "$IP" in
  169.254.*) bad "APIPA address (169.254.x): the router did NOT hand out an IP by DHCP"; add "${R}DHCP not working / direct link without a server${N}";;
  "")        bad "no address at all"; add "${R}No address: DHCP or link${N}";;
  *)         ok "address received";;
esac
NET=$(ip -4 route show dev "$IFACE" | awk '/\/[0-9]+ /&&!/default/{print $1; exit}')

# ========== BLOCK 2: THE LINE ==========
hd "2. THE LINE (stability + speed)"
if [ -n "${GW:-}" ]; then
  L=$(ping -I "$IFACE" -c 20 -i 0.2 -W 1 "$GW" 2>/dev/null | tail -2)
  LOSS=$(echo "$L" | grep -oE '[0-9]+% packet loss' | grep -oE '^[0-9]+')
  MDEV=$(echo "$L" | awk -F/ '/rtt|round-trip/{print $NF+0}')
  echo "  to the gateway: loss ${LOSS:-?}%, jitter ${MDEV:-?} ms"
  [ "${LOSS:-100}" -gt 2 ] 2>/dev/null && { bad "loss to your own gateway: the LAN or Wi-Fi drops"; add "${R}Unstable LAN (Wi-Fi or the cable to the router)${N}"; } || ok "steady to the gateway"
else
  bad "no gateway: cannot check further"
fi
if ping -I "$IFACE" -c 3 -W 2 8.8.8.8 >/dev/null 2>&1; then
  ok "internet works (8.8.8.8 answers)"
  if getent hosts google.com >/dev/null 2>&1; then ok "DNS resolves"; else warn "IP works but names do not resolve: DNS is broken"; add "${Y}Check DNS on the router${N}"; fi
  if command -v speedtest >/dev/null; then
    echo "  measuring speed..."; speedtest --accept-license --accept-gdpr 2>/dev/null | awk '/Download|Upload|Latency/{print "    "$0}'
  fi
else
  bad "no internet (gateway answers, 8.8.8.8 does not)"; add "${R}No internet behind the router: WAN or ISP${N}"
fi

# ========== BLOCK 3: WHO IS ON THE NETWORK / THE ROUTER ==========
hd "3. NETWORK AND ROUTER"
if [ -n "${NET:-}" ] && command -v nmap >/dev/null; then
  CNT=$(nmap -sn -T4 "$NET" 2>/dev/null | grep -c "Nmap scan report")
  echo "  devices in $NET: ${CNT:-?}"
  [ "${CNT:-0}" -le 2 ] && warn "almost nobody visible: client isolation (normal on Wi-Fi) or a direct link"
fi
if [ -n "${GW:-}" ]; then
  MAC=$(ip neigh show "$GW" dev "$IFACE" 2>/dev/null | awk '{print $3; exit}')
  VEN=""; [ -n "$MAC" ] && VEN=$(nmap -sn "$GW" 2>/dev/null | grep -oE '\(.*\)$' | tr -d '()')
  echo "  router: $GW  MAC ${MAC:-?}  ${VEN:+vendor $VEN}"
  echo "  router ports:"; nmap -Pn -T4 -p 22,23,53,80,443,8080,8291 "$GW" 2>/dev/null | awk '/^[0-9]+\/tcp/{print "    "$0}'
fi

# ========== BLOCK 4: Wi-Fi AIR ==========
hd "4. Wi-Fi AIR"
if command -v nmcli >/dev/null; then
  nmcli -f SSID,CHAN,FREQ,SIGNAL,SECURITY dev wifi list --rescan yes 2>/dev/null | head -15
  N24=$(nmcli -f CHAN dev wifi list 2>/dev/null | awk 'NR>1&&$1<=13' | wc -l)
  N5=$(nmcli -f CHAN dev wifi list 2>/dev/null | awk 'NR>1&&$1>=36' | wc -l)
  echo "  networks on 2.4 GHz: $N24 | 5 GHz: $N5"
  [ "${N24:-0}" -gt 8 ] && { warn "2.4 GHz is crowded ($N24 networks): move to 5 GHz / channels 1, 6, 11"; add "${Y}Wi-Fi 2.4 GHz crowded: enable 5 GHz${N}"; }
else warn "no nmcli: cannot scan the air"; fi

# ========== RESULT ==========
hd "VERDICT"
if [ -z "$VERDICT" ]; then
  echo "  ${G}No obvious problems: address OK, line steady, internet and DNS work.${N}"
  echo "  If the complaint is speed or stability on Wi-Fi, compare with the same run over a cable."
else
  echo -e "$VERDICT" | sed 's/^/  → /'
fi
echo
