# Rushy’s dotfiles

## Installation

On a new machine (macOS, Kali, or Ubuntu 26.04 or newer), run:

```bash
curl -fsSL https://raw.githubusercontent.com/panchr/dotfiles/main/install.sh | bash
```

A fresh Ubuntu install may not have curl, so use wget there instead:

```bash
wget -qO- https://raw.githubusercontent.com/panchr/dotfiles/main/install.sh | bash
```

This clones the repository to `~/projects/config/dotfiles` and runs `bootstrap/init.sh`, which installs packages and sets up configuration and Doom. To clone it elsewhere, set `DOTFILES_DIR` (`curl ... | DOTFILES_DIR=~/dotfiles bash`). In an existing clone, run `bootstrap/init.sh` directly.

Configuration is symlinked into place, so pulling updates it, except when a file moves within the repository: re-run `bootstrap/init.sh` after such a pull to point the links at the new paths.

## Layout

Each tool is a component: a folder in `components/` holding its `setup.sh` and the configuration that script links into place, such as `components/ghostty/` with Ghostty's `config`. `bootstrap/init.sh` runs each platform's components in turn; one can also be re-run on its own, e.g. `components/tmux/setup.sh`. On Linux, the desktop apps (Ghostty, Steam and the like) are installed only where a desktop is, so a server or a headless VM gets the rest without them.

### System settings

System settings such as the keyboard, trackpad, Dock, menu bar and power live in `components/system-settings/settings.toml`. They are named for what they do, not for where a platform stores them, so the same file can drive every platform. `init.sh` applies them on macOS through `components/system-settings/macos.py`, and on Ubuntu's desktop through `components/system-settings/ubuntu.py`, which writes them to GNOME's settings. Either rewrites any setting that differs from the file, including one changed in Settings since. To list those differences first and copy the ones worth keeping into `settings.toml`, run:

```bash
components/system-settings/macos.py check
components/system-settings/ubuntu.py check
```

On Ubuntu, a Mac keyboard works as on a Mac, Cmd+C and Option+← among them, through [Toshy](https://github.com/RedBearAK/toshy), which `setup.sh` installs; `ubuntu.py` writes its rules for the file's shortcuts. Toshy takes most keyboards for PC ones, so a keyboard whose Command and Option keys sit as on a Mac goes in `keyboard.mac_layout`, and a mouse that Linux also lists as a keyboard goes in `mouse.listed_as_keyboards`, so that Toshy leaves it alone. Toshy's installer needs `sudo`, asks you once to acknowledge that GNOME has not loaded its window extension yet, and needs a new login before Toshy works.

Keyboard remapping takes effect at the next login.

`setup.sh` also turns on lingering for you (`loginctl enable-linger`), so your systemd user instance runs from boot whether or not you are logged in. tmux runs its panes there, so they survive logging out of the desktop and of SSH, though not a reboot.

### Eternal Terminal

An SSH session ends when the laptop sleeps or changes network. One opened with `et` picks up where it was, from a Mac to an Ubuntu server that are both set up from here. Tag the server in `~/.ssh/config`, and `ssh <server>` opens it with `et`:

```
Host <server>
  Tag eternal
```

That is a function in `components/zsh/sh_functions`, for `ssh` and a server's name typed at a prompt. With an option or a command it is still plain SSH, as it is for git, scp and rsync, and `command ssh <server>` always is. `Tag` needs OpenSSH 9.4, and an older `ssh` refuses the whole file.

`et` itself can also start a command, such as a tmux session to come back to:

```bash
et <server> tmux new -A -s main
```

It logs in with the same keys and `~/.ssh/config` as `ssh`, then moves to its own port, TCP 2022. Options go before the server's name. It reads `ForwardAgent yes` from that config but not a `ForwardAgent` that names a socket, which it needs as `--forward-ssh-agent --ssh-socket <socket>` (`ssh <server>` passes it on). The server side is `components/eternal-terminal/`.

### SSH keys behind Touch ID

[Secretive](https://github.com/maxgoedjen/secretive) keeps SSH keys in the Mac's Secure Enclave and asks for Touch ID each time one is used. A server can have its `sudo` take one of those keys in place of your password, over SSH. `components/ssh/setup.sh` opens Secretive the first time, and the rest is by hand, once:

1. In Secretive, install its agent when it offers to, then make an ECDSA-256 key that requires authentication. The newer ML-DSA kinds are no use to `sudo` yet.
2. Give the server the key's public half, as one its `sudo` accepts.
3. Name the server, as you type it after `ssh`, in `~/.ssh/touch-id-hosts`, one name to a line. SSH then forwards Secretive's agent to it, and no other agent, so for git over SSH there, add the key to GitHub too. For a server tagged `eternal`, `ssh <server>` passes it on to `et` too, but `et` typed by itself needs `--forward-ssh-agent --ssh-socket ~/Library/Containers/com.maxgoedjen.Secretive.SecretAgent/Data/socket.ssh`.

A key never leaves the Mac that made it, so each Mac has its own.

### Install Homebrew formula

When setting up a new Mac, you may want to install some common [Homebrew](https://brew.sh/) formulae. This will install Homebrew and some standard packages:

```bash
./bootstrap/install-packages.sh
```

## Original

This is forked from the original https://github.com/mathiasbynens/dotfiles.

