# Rushy’s dotfiles

## Installation

On a new machine (macOS, Kali or Ubuntu), run:

```bash
curl -fsSL https://raw.githubusercontent.com/panchr/dotfiles/master/install.sh | bash
```

This clones the repository to `~/projects/config/dotfiles` and runs `bootstrap/init.sh`, which installs packages and sets up configuration and Doom. To clone it elsewhere, set `DOTFILES_DIR` (`curl ... | DOTFILES_DIR=~/dotfiles bash`). In an existing clone, run `bootstrap/init.sh` directly.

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

