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

### macOS preferences

To configure macOS system preferences (keyboard mappings, Finder, Dock, menu bar, power management, etc.), run:

```bash
sudo bootstrap/macos.sh
```

This should be run after `init.sh`. A logout/reboot is required for keyboard modifier changes to take effect.

### Install Homebrew formula

When setting up a new Mac, you may want to install some common [Homebrew](https://brew.sh/) formulae. This will install Homebrew and some standard packages:

```bash
./bootstrap/install-packages.sh
```

## Original

This is forked from the original https://github.com/mathiasbynens/dotfiles.

