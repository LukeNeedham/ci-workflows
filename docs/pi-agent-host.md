# Raspberry Pi as the home of Claude Code and Home Assistant

A step-by-step setup of one Raspberry Pi 4B (4 GB) that runs **Home Assistant** (Docker) and a **Claude Code**
session host, booting from an external SSD and reachable from the phone through Tailscale. It is the machine
behind the planned live chat of AppHub, but every step below is useful on its own:
at the end you can `ssh` in from the phone and run `claude`.

> **Status: not tested.** Written from the vendors' documents and from memory, on a machine that has no Pi.
> Commands and flags may have moved. Do step 9 (the checks) before building anything on top, and fix this page
> with what you find.

## Why this layout

- The agent only edits, commits and pushes; **GitHub CI builds**. So the Pi needs git, `gh` and the Claude Code CLI,
  not Gradle, a JDK or the Android SDK. Never install those on it: that keeps a session from trying a local build
  that would flatten a 4 GB machine.
- Home Assistant is the part of the house that must stay up. The agent reads text that others can write (prompt
  injection) and holds a GitHub token, so it runs as a **separate unprivileged user** that cannot touch Home
  Assistant, Docker or `sudo`.
- No port is opened on the router. Everything goes through Tailscale.
- If memory or reliability becomes a problem, move only the Claude part to another machine (an old laptop, a small
  rented server). Nothing below ties Claude to the Pi.

## What you need

- Raspberry Pi 4B, 4 GB, with a fan or heatsinks.
- The official USB-C power supply (5 V, 3 A). A weak charger causes random crashes.
- An Ethernet cable to the router.
- An SSD in a USB 3 enclosure. **Check what is on it:** flashing erases the whole drive. Use a drive you can wipe.
- A computer with [Raspberry Pi Imager](https://www.raspberrypi.com/software/) to flash it, and the phone.
- A GitHub fine-grained token (step 7).

## 1. Flash Raspberry Pi OS to the SSD

1. Connect the SSD to the computer. Open Raspberry Pi Imager.
2. Device: *Raspberry Pi 4*. OS: *Raspberry Pi OS (other)* → **Raspberry Pi OS Lite (64-bit)**. The 32-bit image
   will not run Claude Code. Storage: the SSD (double-check it is the SSD).
3. In the settings (the cog, "Edit settings"): hostname (for example `pi`), your user and a password, **enable SSH
   with public-key login** (paste your public key), set the timezone. Leave Wi-Fi empty: the Pi uses Ethernet.
4. Write. Eject.

## 2. Boot from the SSD

1. Connect the SSD to a **blue** (USB 3) port of the Pi, plug in Ethernet, remove any SD card, power on.
2. A Pi 4 with a recent bootloader boots from USB without further setup. If it does not (no activity on the
   screen or the router's client list after a few minutes), boot it once from an SD card flashed with Imager's
   *Misc utility images → Bootloader → USB Boot*, let it finish, then power off, remove the SD card and try again.
3. Find the Pi in the router's client list and **reserve its address** (DHCP reservation), so it never changes.
4. `ssh <user>@pi.local` (or the address).

## 3. Update and check

```bash
sudo apt update && sudo apt full-upgrade -y
sudo rpi-eeprom-update -a        # bootloader update, applied at the next reboot
sudo reboot
```

After the reboot:

```bash
uname -m                         # must say aarch64
lsblk                            # the root partition should be on sda, not mmcblk0
vcgencmd get_throttled           # 0x0 = fine; anything else = power or heat problem
free -h
```

## 4. Tailscale

```bash
curl -fsSL https://tailscale.com/install.sh | sh
sudo tailscale up
```

Open the link it prints and sign in. Install the Tailscale app on the phone, sign in with the same account. In
the Tailscale admin page you may switch off key expiry for the Pi, or it will drop off the network after about six
months. From the phone you can now reach `pi` by its Tailscale name.

## 5. Docker and Home Assistant

```bash
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker $USER    # your own user only; log out and in again
sudo mkdir -p /opt/homeassistant/config
```

`/opt/homeassistant/compose.yaml`:

```yaml
services:
  homeassistant:
    image: ghcr.io/home-assistant/home-assistant:stable
    container_name: homeassistant
    restart: unless-stopped
    network_mode: host
    volumes:
      - /opt/homeassistant/config:/config
      - /etc/localtime:/etc/localtime:ro
      - /run/dbus:/run/dbus:ro
```

```bash
cd /opt/homeassistant && sudo docker compose up -d
```

Open `http://pi:8123` and create the account. Add `privileged: true` only if a USB or Bluetooth dongle needs it.
This install has **no add-on store**: extra services (an MQTT broker, Zigbee) are more containers in the same file.
Update with `docker compose pull && docker compose up -d`.

**Important:** membership of the `docker` group is the same as root. Only your own user is in it. The Claude user of
step 6 must never be.

## 6. A separate user for Claude

```bash
sudo adduser claude              # a password is fine; no sudo, no docker group
sudo apt install -y git gh
```

Then, as that user (`sudo -iu claude`):

```bash
curl -fsSL https://claude.ai/install.sh | bash     # the native installer; check the Claude Code docs if it fails
claude --version
git config --global user.name  "<your name>"
git config --global user.email "<your noreply address>"
```

Sign in once: run `claude`, choose the **subscription (Claude account)** login. On a machine without a browser it
prints a link: open it on the phone or the computer, sign in, paste the code back. Run `/status` to see that it
says the plan, not an API key. Do **not** set `ANTHROPIC_API_KEY` on this machine: it would switch the usage to API
billing.

## 7. GitHub access for the agent

Create a **fine-grained personal access token** on GitHub: only the repositories the agent works on, with
*Contents* and *Pull requests* read and write (and *Actions* read), **no Administration**, a short expiry that you
renew. As the `claude` user:

```bash
gh auth login --with-token       # paste the token, then press Ctrl-D
gh auth setup-git
```

Never put it in a repository or in an environment file that others can read.

## 8. Work folder and safety rules

```bash
sudo -iu claude
mkdir -p ~/work && cd ~/work
gh repo clone LukeNeedham/ci-workflows
```

- Keep the Home Assistant folder unreadable to `claude`: `sudo chmod 750 /opt/homeassistant` (owned by your user).
- SSH by key only: in `/etc/ssh/sshd_config.d/` add `PasswordAuthentication no`, then `sudo systemctl reload ssh`.
- `sudo apt install -y unattended-upgrades` for security updates.
- Do not install a JDK, Gradle or the Android SDK.

## 9. Checks (do these before building on it)

As `claude`, inside a repository:

1. `claude -p "Say hello and list the files in this folder"` prints an answer. This proves the CLI runs on the Pi.
2. Start `claude`, ask for a small edit, commit, push a branch with `gh`, open a PR. This proves the GitHub token.
3. Memory: in a second `ssh` session run `free -h`, with one Claude session running, then two. Write the numbers
   here: that is the real number of parallel sessions the Pi can take next to Home Assistant.
4. From the phone, over Tailscale only (switch Wi-Fi off), open `http://pi:8123` and `ssh` in.
5. Check `docker stats` shows Home Assistant still comfortable while a session works.

## 10. Backups

Home Assistant can create backups itself (Settings → System → Backups), which land in
`/opt/homeassistant/config/backups`. Copy that folder **off the Pi** regularly (to a cloud drive, another computer,
or a second disk): one SSD is one disk. The Claude user holds nothing that cannot be recreated.

## When something is wrong

| Symptom | Likely cause |
| --- | --- |
| No boot from the SSD | Old bootloader (step 2), a flaky USB-SATA adapter, or the drive not in a blue port |
| Random freezes, `get_throttled` not `0x0` | Weak power supply, or no cooling |
| The SSD disconnects under load | A bus-powered drive that draws too much: use a powered USB hub |
| SSD very slow or resets | UAS problem of some adapters: add `usb-storage.quirks=<vid>:<pid>:u` to `/boot/firmware/cmdline.txt` |
| A session is "Killed" | Out of memory: `dmesg` and look for "oom"; run fewer sessions |
| `claude` asks for an API key | Wrong login type: `/logout`, then sign in with the account |

## Terms and limits

Claude Code on the Pi runs on **your own plan**, for your own use, with the unmodified CLI. Anthropic's terms
assume ordinary individual use and can change without notice, so keep the Pi to your own sessions and do not share
the login. Heavy sessions come out of the plan's limits.

## Next

This page ends where a chat works from the phone's terminal. The AppHub chat screen needs a small relay on the Pi
that starts and resumes sessions and streams their events (the CLI's `--input-format stream-json` and
`--output-format stream-json` modes, to be checked); that is a separate document once step 9 has passed.
