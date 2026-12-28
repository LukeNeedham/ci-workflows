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
  rented server). Nothing below ties Claude to the Pi: [the laptop option](#option-an-old-laptop-as-the-claude-host)
  at the end of this page is that move, and the better layout (Home Assistant on the Pi, Claude on the laptop).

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

## Option: an old laptop as the Claude host

A second machine for the Claude part keeps the agent away from Home Assistant: a crash, a runaway session or a
prompt-injection mistake cannot take the house down. An old x86 laptop is a good fit, because the work is light
(the model runs in the cloud, CI builds the apps) and x86 has no "does it run on ARM" doubt. Example this was
written for: an Acer Aspire V15 (V3-574), Core i7-5557U (2 cores / 4 threads), **16 GB RAM**, 1 TB hard disk,
Ethernet. With 16 GB, several sessions fit, which the 4 GB Pi cannot promise.

**Layout:** the laptop runs Claude Code and (later) the AppHub relay; the Pi keeps Home Assistant alone.
The steps below replace steps 1-3 for the laptop; **steps 4 and 6-9 are the same** (the laptop is on Ubuntu, so the
`apt` commands apply; it needs no Docker and no Home Assistant). Step 5 stays on the Pi.

### L1. Back everything up first

Installing Linux **erases the drive**. Copy what you want to keep to a drive that is **not** the one you will install
on (so not the SSD if that is the install target): the user folders (`Documents`, `Pictures`, `Music`, `Videos`,
`Desktop`, `Downloads`), programs' own data (for example a music player's library and playlists, map files),
browser bookmarks and saved passwords (export them), local email, licence keys, SSH keys and any other drive.
Then **verify the copy by checksums, not by eye**: list every file with a hash on the laptop and on the copy and
compare the two lists. Claude Code can write and run that comparison, but keep it read-only and tell it to read
names, sizes and hashes only: what it reads goes to Anthropic's cloud, so it must not open personal documents.
Fix what is missing and compare again until nothing differs. Only then wipe the laptop.

### L2. Install Ubuntu Server

Ubuntu Server 24.04 LTS (amd64), no desktop: less RAM and heat, security updates for years, and every command of this
page is documented for it. (Debian 12 is the close second.)

1. On another computer, write the Ubuntu Server image to a USB stick (Raspberry Pi Imager, Rufus or balenaEtcher).
2. Boot the laptop from it (the boot-menu key differs by model; often F12 or Esc) with a screen and keyboard
   connected **for this one install**. Choose the drive to install on (see L3), tick **Install OpenSSH server** and
   import your SSH key (the installer can fetch it from GitHub). Give it a hostname.
3. Connect Ethernet, **reserve its address** in the router, remove the USB stick, reboot. From then on it is headless:
   `ssh <user>@<hostname>`.

### L3. Where it boots from

A spinning hard disk makes everything slow, hot, noisy and is the part most likely to fail. Install to an **SSD**: either
a cheap internal SATA SSD (a simple swap on most laptops of this age) or an external USB 3 SSD. Do not install onto the
drive that holds your backup.

### L4. Closed lid, no sleep

```bash
sudo mkdir -p /etc/systemd/logind.conf.d
printf '[Login]\nHandleLidSwitch=ignore\nHandleLidSwitchExternalPower=ignore\nHandleLidSwitchDocked=ignore\n' \
  | sudo tee /etc/systemd/logind.conf.d/lid.conf
sudo systemctl mask sleep.target suspend.target hibernate.target hybrid-sleep.target
sudo systemctl restart systemd-logind
```

Test it: close the lid and `ssh` in from another device. The screen needs no setting: with the lid closed it is off.

### L5. Heat, for a laptop that runs 24/7

- **Do less:** a headless server idles at a few percent CPU, much cooler than a desktop. Switching turbo off removes the
  hottest spikes, and 3.1 GHz is plenty here: `echo 1 | sudo tee /sys/devices/system/cpu/intel_pstate/no_turbo`
  (does not survive a reboot; `TLP` with `CPU_BOOST_ON_AC=0` makes it permanent).
- **Watch it:** `sudo apt install lm-sensors`, then `sensors`. Idle temperatures of about 40-55 °C are fine; sustained
  80 °C or more means cleaning or a lower cap.
- **Clean it:** an old laptop is usually full of dust. Blow out the fan and fins with compressed air (hold the fan still),
  and renew the dried CPU thermal paste if it is still hot.
- **Airflow:** a hard surface, never a bed or sofa; raise the back or stand it on edge without blocking the vents; away
  from walls and the router. If the hot air leaves through the keyboard area, or it still runs hot closed, leave the lid
  open at about 90 degrees (the screen still turns off).
- **Battery:** a battery kept at 100% and warm ages fast, and a swollen one is a fire risk. If it is weak or bulging, take
  it out and run on mains; otherwise it works as a small UPS.
- **Noise:** a whirr from an old laptop is the fan or the disk. Loud clicking or grinding from the disk means back up
  now and replace it.

### L6. Then continue

Do steps 4 (Tailscale), 6 (the `claude` user), 7 (GitHub token), 8 (work folder and rules) and 9 (checks) on the
laptop. In step 9 the memory test should show far more headroom than on the Pi: write the numbers here.

Power use is higher than the Pi's: roughly 8-15 W idle with the screen off (an estimate), so about 70-130 kWh a year.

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

This page ends where a chat works from the phone's terminal. The AppHub chat screen and the items of
[items.md](items.md) (phase 2: a note or a wish sent to this machine, which starts a session on it) need a small
**relay** on the machine. The relay runs the same on the Pi and on the laptop. Its design is
[remote-claude.md](remote-claude.md) (to be built once step 9 has passed); what it has to offer, from `items.md`:

- **Receive an item:** an authenticated endpoint that takes `item.json` and its images and the repo (which must be in
  [`apps.json`](../apps.json)), idempotent by the item's id, and acknowledges it. AppHub keeps the item in its outbox
  until the acknowledgement.
- **Start a session for an item** by id (a `later` item waits for AppHub's Start button; an item asked by another app is
  always `later`).
- **State of an item** and of every item of a repo, worked out from the open and merged PRs that list the id in
  `pr.json`, never stored as a status.
- **The chat of a session:** start, resume, stream events, send a message, confirm a tool, stop. Each session has a
  **stable id**, because `pr.json` `session` may be the AppHub link of that session.
- **Who may call it:** only AppHub, over Tailscale (the caller's Tailscale identity and a pairing secret). Never the
  internet.
- **The machine is not tied to the Pi:** every point above holds on the laptop.

The relay talks to the CLI through its streaming JSON modes (`--input-format stream-json`,
`--output-format stream-json`), which are to be checked against the current Claude Code documentation first.
