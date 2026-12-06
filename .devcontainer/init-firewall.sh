#!/bin/bash
# Brannmur for dev-containeren: stenger all trafikk ut, bortsett fra nettstedene under.
# Kjøres automatisk hver gang containeren starter (postStartCommand).
# Basert på Anthropics referanse (github.com/anthropics/claude-code/.devcontainer).
#
# Trenger du et nytt nettsted: legg det til i ALLOWED_DOMAINS og bygg containeren på nytt
# (Cmd+Shift+P → «Dev Containers: Rebuild Container»).
set -euo pipefail
IFS=$'\n\t'

ALLOWED_DOMAINS=(
  # Claude Code
  api.anthropic.com
  claude.ai
  console.anthropic.com
  statsig.com
  sentry.io
  # VS Code og utvidelser
  marketplace.visualstudio.com
  vscode.blob.core.windows.net
  update.code.visualstudio.com
  # Python-pakker (pip install)
  pypi.org
  files.pythonhosted.org
  # Kartfliser til osm-kartet (skjermbilder/test inni containeren)
  tiles.openfreemap.org
)

# Behold Dockers interne navneoppslag før vi tømmer reglene
DOCKER_DNS_RULES=$(iptables-save -t nat | grep "127\.0\.0\.11" || true)
iptables -F; iptables -X
iptables -t nat -F; iptables -t nat -X
iptables -t mangle -F; iptables -t mangle -X
ipset destroy allowed-domains 2>/dev/null || true
if [ -n "$DOCKER_DNS_RULES" ]; then
  iptables -t nat -N DOCKER_OUTPUT 2>/dev/null || true
  iptables -t nat -N DOCKER_POSTROUTING 2>/dev/null || true
  echo "$DOCKER_DNS_RULES" | xargs -L 1 iptables -t nat
fi

# DNS, SSH (git) og trafikk inni containeren
iptables -A OUTPUT -p udp --dport 53 -j ACCEPT
iptables -A INPUT -p udp --sport 53 -j ACCEPT
iptables -A OUTPUT -p tcp --dport 22 -j ACCEPT
iptables -A INPUT -p tcp --sport 22 -m state --state ESTABLISHED -j ACCEPT
iptables -A INPUT -i lo -j ACCEPT
iptables -A OUTPUT -o lo -j ACCEPT

ipset create allowed-domains hash:net

# GitHub (git push/pull): alle adresseområdene GitHub oppgir
echo "Henter GitHubs adresser ..."
gh_ranges=$(curl -s --connect-timeout 10 https://api.github.com/meta)
if ! echo "$gh_ranges" | jq -e '.web and .api and .git' >/dev/null; then
  echo "FEIL: fikk ikke GitHubs adresser"
  exit 1
fi
while read -r cidr; do
  [[ "$cidr" =~ ^[0-9]{1,3}(\.[0-9]{1,3}){3}/[0-9]{1,2}$ ]] || { echo "FEIL: rar adresse fra GitHub: $cidr"; exit 1; }
  ipset add allowed-domains "$cidr"
done < <(echo "$gh_ranges" | jq -r '(.web + .api + .git)[]' | aggregate -q)

# De andre nettstedene. Ett som ikke svarer stopper ikke brannmuren (den blir bare strengere).
for domain in "${ALLOWED_DOMAINS[@]}"; do
  ips=$(dig +noall +answer A "$domain" | awk '$4 == "A" {print $5}')
  if [ -z "$ips" ]; then
    echo "ADVARSEL: fant ikke $domain, hopper over"
    continue
  fi
  while read -r ip; do
    [[ "$ip" =~ ^[0-9]{1,3}(\.[0-9]{1,3}){3}$ ]] || continue
    ipset add allowed-domains "$ip" -exist
  done <<< "$ips"
  echo "Tillatt: $domain"
done

# Maskinen containeren kjører på (VS Code snakker med containeren herfra)
HOST_IP=$(ip route | grep default | cut -d" " -f3)
[ -n "$HOST_IP" ] || { echo "FEIL: fant ikke vertsmaskinen"; exit 1; }
HOST_NETWORK=$(echo "$HOST_IP" | sed "s/\.[0-9]*$/.0\/24/")
iptables -A INPUT -s "$HOST_NETWORK" -j ACCEPT
iptables -A OUTPUT -d "$HOST_NETWORK" -j ACCEPT

# Alt annet stenges
iptables -P INPUT DROP
iptables -P FORWARD DROP
iptables -P OUTPUT DROP
iptables -A INPUT -m state --state ESTABLISHED,RELATED -j ACCEPT
iptables -A OUTPUT -m state --state ESTABLISHED,RELATED -j ACCEPT
iptables -A OUTPUT -m set --match-set allowed-domains dst -j ACCEPT
iptables -A OUTPUT -j REJECT --reject-with icmp-admin-prohibited

# Kontroll: example.com skal være stengt, GitHub åpent
if curl -s --connect-timeout 5 https://example.com >/dev/null 2>&1; then
  echo "FEIL: brannmuren slipper gjennom example.com"
  exit 1
fi
if ! curl -s --connect-timeout 5 https://api.github.com/zen >/dev/null 2>&1; then
  echo "FEIL: brannmuren stenger GitHub"
  exit 1
fi
echo "Brannmuren er på: bare godkjente nettsteder slipper gjennom."
