# Utviklingsmiljøet (ikke det som kjører i drift: det er Dockerfile i roten).
# Bygd på Anthropics referanseoppsett (github.com/anthropics/claude-code/.devcontainer),
# men med Python i stedet for Node.
FROM python:3.12-bookworm

# Verktøy: git og gh, brannmur (iptables/ipset), og Chromium til skjermbilder av kartet
RUN apt-get update && apt-get install -y --no-install-recommends \
      git gh sudo less nano procps curl jq sqlite3 \
      iptables ipset iproute2 dnsutils aggregate \
      chromium fonts-dejavu-core \
  && apt-get clean && rm -rf /var/lib/apt/lists/*

# Vanlig bruker (ikke root), med samme uid som på Macen
ARG USERNAME=dev
ARG USER_UID=1000
RUN useradd -m -s /bin/bash -u $USER_UID $USERNAME \
  && mkdir -p /workspace /home/$USERNAME/.claude \
  && chown -R $USERNAME:$USERNAME /workspace /home/$USERNAME/.claude

# Python-pakkene ligger utenfor prosjektmappa (Macens .venv virker ikke på Linux)
ENV VIRTUAL_ENV=/opt/venv
ENV PATH=/opt/venv/bin:$PATH
COPY requirements.txt /tmp/requirements.txt
RUN python -m venv /opt/venv \
  && pip install --no-cache-dir -r /tmp/requirements.txt pytest pillow playwright \
  && chown -R $USERNAME:$USERNAME /opt/venv

# Brannmuren: bare dette skriptet får kjøre som root
COPY .devcontainer/init-firewall.sh /usr/local/bin/init-firewall.sh
RUN chmod 755 /usr/local/bin/init-firewall.sh \
  && echo "$USERNAME ALL=(root) NOPASSWD: /usr/local/bin/init-firewall.sh" > /etc/sudoers.d/firewall \
  && chmod 0440 /etc/sudoers.d/firewall

ENV DEVCONTAINER=true
ENV EDITOR=nano
WORKDIR /workspace
USER $USERNAME
