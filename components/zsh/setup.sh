#!/bin/bash
#
# zsh: the login shell, zshenv and zshrc, and their plugins (submodules).

set -euxo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/../../bootstrap/lib.sh"

git -C "$CONFIG_DIR" submodule init
git -C "$CONFIG_DIR" submodule update

if [ "$PLATFORM" != macos ]; then
	# Not every Linux logs in to zsh: Ubuntu, and Kali's containers, run bash.
	user=$(id -un)
	login_shell=$(getent passwd "$user" | cut -d: -f7)
	if [ "$(basename "$login_shell")" != zsh ]; then
		sudo chsh -s "$(command -v zsh)" "$user"
	fi

	# Debian-family distributions name the binary batcat to avoid a clash with
	# another package, but zshrc and its fzf previews call bat.
	if [ -x /usr/bin/batcat ]; then
		mkdir -p ~/.local/bin
		ln -s -f /usr/bin/batcat ~/.local/bin/bat
	fi
	# fd has the same problem: there it's fdfind.
	if [ -x /usr/bin/fdfind ]; then
		mkdir -p ~/.local/bin
		ln -s -f /usr/bin/fdfind ~/.local/bin/fd
	fi
fi

# Distributions such as Kali ship their own ~/.zshrc; keep it aside rather
# than clobbering it.
if [ -f ~/.zshrc ] && [ ! -L ~/.zshrc ]; then
	mv -f ~/.zshrc ~/.zshrc.bak
fi
# Dotfiles are symlinked so they are kept up-to-date when the repository is
# pulled.
ln -s -f "$COMPONENTS_DIR/zsh/sh_functions" ~/.sh_functions
ln -s -f "$COMPONENTS_DIR/zsh/zshenv" ~/.zshenv
ln -s -f "$COMPONENTS_DIR/zsh/zshrc" ~/.zshrc
