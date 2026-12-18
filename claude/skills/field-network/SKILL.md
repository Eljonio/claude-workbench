---
name: field-network
description: Hands-on work on a client's small-office network — read-only reconnaissance, giving a segment DHCP and internet from your laptop, managing Windows machines remotely (and why you can't without an agent on them), remote monitoring with a jump box, diagnosing "slow / unstable internet" by measurement, network printers and scanners on Linux, routers reset by the customer, two routers in one network (two DHCP servers). Includes `network-doctor.sh`, a one-run diagnosis. Use on a site visit or when setting up a client's network remotely. Only on networks you are authorized to work on.
---

# Field networks: a working guide

Last updated: **2026-12-18**

Ordinary small-office networks: router → switch → PCs, printers, TV, plus reconnaissance and remote access. Learned on
an accounting office, a business-centre office, a coffee shop and a municipal office.

**Authorization first.** Scanning, DHCP and NAT on someone else's network are actions on their infrastructure. Do them
only with the owner's or the integrator's permission, on the site you were called to. Claude Code's auto mode may block
subnet scans, `dnsmasq`, `iptables` and "a second address plus a route" as access to a foreign network; that is
expected. On site, ask the user to switch to manual approval, or batch the blocked commands into one described script
for the user to run.

## 0. The laptop as a tool

A Linux laptop with root and two interfaces: Ethernet (`eth0` below; plug it into the site's LAN for reconnaissance,
DHCP, NAT) and Wi-Fi (`wlan0`; your own uplink, through which you can share internet to the site).

Principle: **the cable and the VPN are only transport.** Commands on someone else's machine are run by **that machine's
own agent** (an SSH server). Without an agent on the target, you can only look, scan and serve the network, not change
the machine's settings.

## 1. Reconnaissance (read-only, breaks nothing)

```bash
# 1. What the site's DHCP gave you: subnet, gateway, DNS
ip addr show eth0; ip route; resolvectl dns eth0

# 2. Who else is in the subnet (L2, ARP: quiet, doesn't show up in the router's logs)
sudo arp-scan --interface=eth0 --localnet

# 3. Sweep neighbouring / legacy subnets (sites often run 2–3 networks at once)
for net in 192.168.0.0/24 192.168.100.0/24 10.0.0.0/24 169.254.0.0/16; do
  echo "-- $net --"; sudo arp-scan --interface=eth0 $net --retry=1 2>&1 | grep -E '[0-9]'
done

# 4. What devices / which ports (this is active, use when you need ports)
nmap -sn 192.168.1.0/24
nmap -p 22,80,443,8291,9100,515,631 192.168.1.1   # 8291 MikroTik Winbox, 9100 raw printing, 515/631 LPD/IPP

# 5. Printers announce themselves
avahi-browse -a -t -r 2>&1 | grep -iA6 -E 'ipp|printer'

# 6. Listen passively: who talks to whom, whose broadcasts (sends nothing)
sudo tcpdump -i eth0 -n -c 200
```

`arp-scan` is the quietest map. `nmap -sn` is more active, `nmap -p` fully active. In `arp-scan` output the third
column is the MAC; its first three bytes (OUI) often give the vendor: Canon/HP = printer, MikroTik/Ubiquiti = network
gear, Intel = PC.

## 2. Serving the network from the laptop (broken DHCP on site, or a direct link)

```bash
sudo ip addr add 192.168.50.1/24 dev eth0 && sudo ip link set eth0 up        # you are the gateway
sudo dnsmasq --interface=eth0 --bind-interfaces \
  --dhcp-range=192.168.50.50,192.168.50.150,255.255.255.0,2m \
  --dhcp-option=3,192.168.50.1 --dhcp-option=6,1.1.1.1 --log-dhcp --no-daemon   # every OFFER/REQUEST on screen
sudo sysctl -w net.ipv4.ip_forward=1                                          # share internet eth0 → wlan0
sudo iptables -t nat -A POSTROUTING -o wlan0 -j MASQUERADE
sudo iptables -A FORWARD -i eth0 -o wlan0 -j ACCEPT
sudo iptables -A FORWARD -i wlan0 -o eth0 -m state --state RELATED,ESTABLISHED -j ACCEPT
```
Never start a second DHCP server on a live office LAN: only on a direct link or an isolated segment. Clean up after
yourself (stop dnsmasq, delete the rules and the address).

## 3. The main lesson: you can't manage someone's Windows over the network without an agent

With transport in place, there was still nothing to run commands with:
- impacket / winexe: blocked by Claude Code's safety checks;
- admin shares `C$` / `ADMIN$`: closed by UAC remote restrictions (`LocalAccountTokenFilterPolicy=0`);
- spoolss RPC (remote printer setup): refused;
- SMB worked only as a read-only guest (`smbclient -N`).

**Fix: enable OpenSSH Server on the Windows machine itself** (in person, once):
```powershell
Add-WindowsCapability -Online -Name OpenSSH.Server~~~~0.0.1.0
Start-Service sshd; Set-Service sshd -StartupType Automatic
New-NetFirewallRule -Name sshd -DisplayName 'OpenSSH' -Enabled True -Direction Inbound -Protocol TCP -Action Allow -LocalPort 22
```
After that you manage the PC like a server, network settings included.

**Guest SMB on newer Windows** ("the shared folder used to open without a password, now it doesn't"):
```
reg add HKLM\SYSTEM\CurrentControlSet\Services\LanmanWorkstation\Parameters /v AllowInsecureGuestAuth /t REG_DWORD /d 1 /f
```
plus turn off "password protected sharing" on both PCs. It lowers security; say so and let the owner decide.

## 4. Remote monitoring ("see every device, keep it up, fix it remotely")

A **jump box** (mini-PC or Raspberry Pi 4 with Linux) in the rack. Outward: ZeroTier (or another overlay VPN), so you
get in from anywhere without a public IP or port forwarding. Inward: a LAN scanner, a dashboard, an SSH hub to the
machines (with OpenSSH on them, section 3).

**MikroTik runs ZeroTier itself** (RouterOS 7.5+, official package), so the router can join your network without a
jump box. Install the `zerotier` package matching the RouterOS version and update it after EVERY RouterOS upgrade
(otherwise the link silently drops); don't block outgoing UDP; UPnP/NAT-PMP helps peer-to-peer; avoid symmetric and
double NAT; prefer 64-bit ARM hardware.

Self-hosted mapping (Docker on the jump box):
- **NetAlertX** (formerly PiAlert): constant LAN scanning, a live device inventory, **alerts when a new or unknown
  device appears** or one drops off; a map, a NOC wallboard, Prometheus metrics, several VLANs in one view.
- **Netdisco**: with a **managed switch with SNMP**, maps **MAC ↔ switch port** (what is plugged where), topology and
  inventory, in PostgreSQL.

NetAlertX for presence and alerts, plus Netdisco (if the switches are managed) for port mapping.

## 5. "Slow / unstable internet": measure and locate, don't guess

A typical complaint: "the ISP promised 50, we get 20, and it's unstable". People almost always sit on Wi-Fi and confuse
"Wi-Fi" with "internet". Prove it with a cable. Quick version: `sudo bash network-doctor.sh [interface]`.

```bash
ip -br a; ip r | grep default
ethtool eth0 | grep -iE "Speed|Link detected"          # 100 vs 1000 Mb/s = the ceiling

# 1. THE DECISIVE TEST: speed over Wi-Fi vs over a cable
speedtest --accept-license --accept-gdpr               # cable ≈ plan → Wi-Fi is to blame; cable low too → ISP or router

# 2. Jitter and loss to the GATEWAY (first hop). Already jumping here → Wi-Fi or LAN, NOT the ISP
ping -I <iface> -c 30 -i 0.2 <gw>                      # cable: ~1 ms, steady; Wi-Fi: jumps 1→200 ms; read mdev and loss

# 3. Where it gets lost on the way out
mtr -I <iface> --report --report-cycles 200 8.8.8.8

# 4. Instability over time: a short test does NOT catch it. Log 15+ minutes:
ping -I <iface> -D -c 900 -i 1 <target> > gw.log &     # -D = timestamps; then grep for loss and spikes
#   don't unplug the cable before the end, or there is no log

# 5. Wi-Fi: channel, signal, standard (iw scan is often empty while the card is busy; use nmcli)
nmcli -f SSID,CHAN,SIGNAL,RATE dev wifi list --rescan yes
nmcli -f CHAN dev wifi list | awk 'NR>1&&$1<=13{c[$1]++}END{for(i=1;i<=13;i++)print i,c[i]}'   # 2.4 GHz crowding
```

Reading it:
- **Mbit/s = speed** (pipe width), **ms = latency**, **jitter (mdev) = how much latency varies**. A one-off speed test
  catches speed but NOT instability; that needs a long ping log.
- **2.4 GHz is slow and crowded.** Only channels **1/6/11** don't overlap. 5 GHz is several times faster and freer:
  first check whether the access point has 5 GHz and whether it is on.
- Jitter hurts calls, video and games more than low speed.
- In a large corporate network, touch access points and routers **only with the integrator's knowledge** (servers,
  VoIP depend on them).
- A GSM VoIP gateway (e.g. Yeastar TG series) is telephony, not a router; don't look for internet in it.

## 6. A network MFP on Linux: printing and SCANNING

Printing and scanning are **two separate stacks**. The printer printing doesn't mean the scanner works.

```bash
# Printing (CUPS)
avahi-browse -rt _ipp._tcp
sudo lpadmin -p Office_MFP -E -v ipp://<IP>/ipp/print -m everywhere && sudo lpadmin -d Office_MFP

# Scanning (SANE): modern MFPs (AirPrint/Mopria) scan over eSCL/AirScan; vendor drivers are usually NOT needed
scanimage -L; airscan-discover; avahi-browse -rt _uscan._tcp
scanimage -d '<device>' --format=jpeg -o /tmp/t.jpg
```
The backend is the `sane-airscan` package (in Ubuntu 24.04 by default). ⚠ **The most common cause of "scanning doesn't
work"**: the scanner is visible and `scanimage` works, but **there is no scanning application** on the desktop. Install
`simple-scan` (Document Scanner) and `xsane` and put a shortcut on the desktop before chasing drivers. If
`scanimage -L` is empty: enable AirPrint/Mopria/"Network Scan" in the MFP's web admin, and check the client and the
MFP are on one L2 segment (mDNS doesn't cross routers or VLANs).

## 7. The customer reset the router: how to avoid a trip

After a reset, the router's WAN is DHCP; PPPoE and Wi-Fi settings are gone.
1. **IPoE** (DHCP + binding by MAC or port) on the ISP side: internet survives a reset of any router.
2. **Vendor provisioning presets** (TP-Link Aginet Config, Mercusys Agile Config): the ISP's PPPoE/Wi-Fi go into the
   factory defaults and survive a reset. Check model support.
3. **TR-069 + GenieACS:** the ACS pushes settings by serial number, but the router must know the ACS address after a
   reset (ISP firmware, a MikroTik default script via Netinstall, rarely DHCP option 43). Never expose 7547 to the
   internet.

## 8. Two routers in one network: two DHCP servers

Complaint "the network is unstable: internet comes and goes" + more than one router on site → **count the DHCP
servers first.**

```bash
# 1. How many DHCP servers answer (must be ONE)
sudo nmap --script broadcast-dhcp-discover --script-args broadcast-dhcp-discover.timeout=6 -e <iface>

# 2. Who is who: compare the gateway's MAC with the access points' BSSIDs (on many consumer routers LAN MAC = 2.4 GHz BSSID)
sudo arping -c 3 -I <iface> <gateway ip>
sudo iw dev wlan0 scan | grep -E '^BSS|SSID:|freq:|signal:|primary channel|secondary channel offset'

# 3. Is there internet through EACH gateway: a second address plus its own routing table
sudo arping -D -c 2 -I <iface> 192.168.2.250                    # is the address free?
sudo ip addr add 192.168.2.250/24 dev <iface>
sudo ip route add default via 192.168.2.1 dev <iface> table 142
sudo ip rule add from 192.168.2.250 lookup 142 priority 1000
curl -s -m 12 --interface 192.168.2.250 -o /dev/null -w '%{speed_download}\n' 'https://speed.cloudflare.com/__down?bytes=40000000'   # bytes/s ×8/1e6 = Mbit/s
ping -I 192.168.2.250 -c 10 1.1.1.1
sudo ip rule del from 192.168.2.250 lookup 142; sudo ip route flush table 142; sudo ip addr del 192.168.2.250/24 dev <iface>   # clean up

# 4. "Wi-Fi drops": who asked to disconnect, the access point or the laptop itself
journalctl -b --since "-2h" | grep -E 'CTRL-EVENT-DISCONNECTED|audit: op="connection-(add-)?activate"'
#   locally_generated=1 + pid of gnome-shell / gnome-control-center = someone switched networks by hand, not a drop

# 5. Find a device after a mode or address change, by MAC
sudo nmap -sn -n -e <iface> 192.168.1.0/24 | awk '/Nmap scan report/{ip=$5} /MAC Address/{print ip"\t"$3}' | grep -i '<MAC prefix>'
```

Reading it:
- Two DHCP answers with different subnets = the second router is plugged **LAN to LAN** with DHCP on. Whoever got an
  address from it has no internet until they reconnect. Hence "works, then doesn't".
- Fix: turn off DHCP on the second router, or switch it to access-point mode. **Keenetic routers with an A/B switch on
  the case: position B = "Extender/Repeater"**: DHCP turns off and it takes its address from the main router, **no
  admin password needed**. Over a cable it works as an access point at full speed; over Wi-Fi as a repeater, slower.
- Keenetic login over its API: `GET /auth` → headers `X-NDM-Realm`, `X-NDM-Challenge` and a cookie; then `POST /auth`
  with `{"login": L, "password": sha256(challenge + md5("L:realm:password"))}` (checked against the router's own web
  code, `getEncryptedPassword`). Never brute-force: login locks after a few failures.
- Keenetic reset: unplug the network cables, hold Reset until "Status" blinks fast (10–12 s). Not longer than 30 s, or
  it enters recovery and waits for firmware over TFTP.
- 2.4 GHz: two routers on neighbouring channels (1 and 2) at 40 MHz overlap; use 20 MHz and channels from 1/6/11. On
  5 GHz the blocks 36–48 and 149–161 don't interfere.

## Safety rules

- Reconnaissance is **read-only** (arp-scan, tcpdump, ip). Active nmap only when needed.
- Production office PCs (accounting) are changed **only in person, with tests, reversibly** (save the old settings
  first; a profile tool like NetSetMan can restore them).
- Don't touch a router without confirmed access; a reset is a last resort, with the WAN settings written down first.
- Before changing the network, check that critical servers (accounting database, file server) are reachable, on site.

## Sources

- MikroTik: help.mikrotik.com/docs → RouterOS → ZeroTier · docs.zerotier.com/mikrotik
- NetAlertX: github.com/netalertx/NetAlertX · Netdisco: netdisco.org
