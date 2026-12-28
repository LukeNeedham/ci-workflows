# A home machine for Claude Code (an old laptop, headless)

A step-by-step setup of one old x86 laptop that runs **Claude Code** sessions at home, reachable from the phone through
Tailscale, with no screen, no keyboard and the lid closed. It is the machine behind the planned live chat of AppHub
([remote-claude.md](remote-claude.md)) and the items of [items.md](items.md), but every step below is useful on its
own: at the end you can `ssh` in from the phone and run `claude`.

The example it was written for: an Acer Aspire V15 (V3-574), Core i7-5557U (2 cores / 4 threads), **16 GB RAM**,
1 TB hard disk, Ethernet. Any similar x86 machine with 8 GB or more will do.

> **Status: not tested.** Written from the vendors' documents and from memory, on a machine that has no laptop to try it on.
> Commands and flags may have moved. Do step 11 (the checks) before building anything on top, and fix this page
> with what you find.

## Why this layout

- The agent only edits, commits and pushes; **GitHub CI builds**. So the machine needs git, `gh` and the Claude Code CLI,
  not Gradle, a JDK or the Android SDK. Never install those on it: that keeps a session from trying a local build
  that would flatten an old laptop.
- The agent reads text that others can write (prompt injection) and holds a GitHub token, so it runs as a **separate
  unprivileged user** that has no `sudo` and cannot touch the rest of the machine.
- No port is opened on the router. Everything goes through Tailscale.
- **Home Assistant is not part of this.** It runs on its own Raspberry Pi, on the local network only, with no
  Tailscale and no agent. Keeping the agent off that box is deliberate: a crash or an attack on the agent has no path to the house.
- One machine, one owner, one plan login: see [Terms and limits](#terms-and-limits).

## What you need

- The laptop, plugged into the router with **Ethernet**, and its power supply.
- An **SSD** to install on: a cheap internal SATA SSD, or an external USB 3 SSD. A spinning hard disk makes everything slow,
  hot and noisy, and is the part most likely to fail. **Check what is on it:** installing erases the whole drive.
- A USB stick (8 GB or more) for the installer, and another computer to write it.
- Somewhere to back up the laptop's files that is **not** the drive you will install on.
- A screen and keyboard for the install, **once**. After that it is headless.
- The phone, and a GitHub fine-grained token (step 9).

## 1. Back everything up first

Installing Linux **erases the drive**. Copy what you want to keep to a drive that is not the install target: the user
folders (`Documents`, `Pictures`, `Music`, `Videos`, `Desktop`, `Downloads`), programs' own data (for example a music
player's library and playlists, map files), browser bookmarks and saved passwords (export them), local email, licence
keys, SSH keys and any other drive. Then **verify the copy by checksums, not by eye**: list every file with a hash on
the laptop and on the copy and compare the two lists. Claude Code can write and run that comparison, but keep it
read-only and tell it to read names, sizes and hashes only: what it reads goes to Anthropic's cloud, so it must not
open personal documents. Fix what is missing and compare again until nothing differs. Only then wipe the laptop.

## 2. Install Ubuntu Server

Ubuntu Server 24.04 LTS (amd64), no desktop: less RAM and heat, security updates for years, and every command of this page
is documented for it. (Debian 12 is the close second.)

1. On another computer, write the Ubuntu Server image to the USB stick (Raspberry Pi Imager, Rufus or balenaEtcher).
2. Boot the laptop from it (the boot-menu key differs by model; often F12 or Esc) with a screen and keyboard connected
   **for this one install**. Choose the SSD to install on (step 3), tick **Install OpenSSH server** and import your SSH
   key (the installer can fetch it from GitHub). Give it a hostname, for example `factory`.
3. Connect Ethernet, **reserve its address** in the router (a DHCP reservation, so it never changes), remove the USB
   stick, reboot. From then on it is headless: `ssh <user>@<hostname>`.

## 3. Where it boots from

Install to the **SSD**, never to the old hard disk. Do not install onto the drive that holds your backup.

## 4. Closed lid, no sleep

```bash
sudo mkdir -p /etc/systemd/logind.conf.d
printf '[Login]\nHandleLidSwitch=ignore\nHandleLidSwitchExternalPower=ignore\nHandleLidSwitchDocked=ignore\n' \
  | sudo tee /etc/systemd/logind.conf.d/lid.conf
sudo systemctl mask sleep.target suspend.target hibernate.target hybrid-sleep.target
sudo systemctl restart systemd-logind
```

Test it: close the lid and `ssh` in from another device. The screen needs no setting: with the lid closed it is off.

## 5. Heat, for a laptop that runs 24/7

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
- **Noise:** a whirr from an old laptop is the fan or the disk. Loud clicking or grinding from a disk means back up now
  and replace it.

## 6. Update and check

```bash
sudo apt update && sudo apt full-upgrade -y
sudo apt install -y unattended-upgrades git gh
sudo reboot
```

After the reboot:

```bash
uname -m                         # must say x86_64
lsblk                            # the root partition should be on the SSD, not the old hard disk
free -h
```

Also make SSH key-only: add `PasswordAuthentication no` in a file under `/etc/ssh/sshd_config.d/`, then
`sudo systemctl reload ssh`.

## 7. Tailscale

```bash
curl -fsSL https://tailscale.com/install.sh | sh
sudo tailscale up
```

Open the link it prints and sign in. Install the Tailscale app on the phone, sign in with the same account. Turn on
two-factor authentication for that account, and in the Tailscale admin page you may switch off key expiry for this
machine, or it will drop off the network after about six months. From the phone you can now reach the laptop by its
Tailscale name, from anywhere. At home you can also use its local address.

## 8. A separate user for Claude

```bash
sudo adduser claude              # a password is fine; no sudo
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

## 9. GitHub access for the agent

Create a **fine-grained personal access token** on GitHub: only the repositories the agent works on, with
*Contents* and *Pull requests* read and write (and *Actions* read), **no Administration**, a short expiry that you
renew. As the `claude` user:

```bash
gh auth login --with-token       # paste the token, then press Ctrl-D
gh auth setup-git
```

Never put it in a repository or in an environment file that others can read.

## 10. Work folder and safety rules

```bash
sudo -iu claude
mkdir -p ~/work && cd ~/work
gh repo clone LukeNeedham/ci-workflows
```

- Do not install a JDK, Gradle or the Android SDK.
- The `claude` user has no `sudo`; keep it that way.
- Nothing on the laptop is irreplaceable: the repositories are on GitHub, and the sessions' logs can be lost.

## 11. Checks (do these before building on it)

As `claude`, inside a repository:

1. `claude -p "Say hello and list the files in this folder"` prints an answer. This proves the CLI runs on the machine.
2. Start `claude`, ask for a small edit, commit, push a branch with `gh`, open a PR. This proves the GitHub token.
3. Memory: in a second `ssh` session run `free -h` and `ps -o rss,pcpu -C claude` with one Claude session running,
   then two, then after an hour of work. Write the numbers here: that is the real number of parallel sessions the
   machine can take (the relay design assumes a handful).
4. From the phone, with Wi-Fi off and Tailscale on, `ssh` in.
5. Close the lid for a night and check that it is still reachable, and look at `sensors`.

## When something is wrong

| Symptom | Likely cause |
| --- | --- |
| Does not boot from the stick | Wrong boot-menu key, or Secure Boot on: turn it off in the firmware settings |
| Closing the lid suspends it | Step 4 not applied, or the firmware itself sleeps on lid close |
| Runs hot, fan loud | Dust, dried thermal paste, no airflow, turbo on (step 5) |
| Random shutdowns | Overheating, or a worn battery: take it out and run on mains |
| A session is "Killed" | Out of memory: `dmesg` and look for "oom"; run fewer sessions |
| `claude` asks for an API key | Wrong login type: `/logout`, then sign in with the account |
| Cannot reach it from the phone | Tailscale off on the phone, key expired, or the laptop lost power |

## Terms and limits

Claude Code on the laptop runs on **your own plan**, for your own use, with the unmodified CLI. Anthropic's terms
assume ordinary individual use and can change without notice, so keep it to your own sessions and do not share the
login. Heavy sessions come out of the plan's limits. Running cost: electricity only (a laptop at roughly 8-15 W idle,
an estimate, is about 70-130 kWh a year).

## Next

This page ends where a chat works from the phone's terminal. The AppHub chat screen and the items of
[items.md](items.md) (phase 2: a note or a wish sent to this machine, which starts a session on it) need a small
**relay** on the machine. Its design is [remote-claude.md](remote-claude.md) (to be built once step 11 has passed);
what it has to offer, from `items.md`:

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

The relay talks to the CLI through its streaming JSON modes (`--input-format stream-json`,
`--output-format stream-json`), which are to be checked against the current Claude Code documentation first.
