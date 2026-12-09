# lib.sh holds the setup steps shared by the bootstrap scripts. Source it after
# setting SCRIPT_DIR (this directory) and CONFIG_DIR (the repository root).

is_kali() {
	[ -r /etc/os-release ] && (. /etc/os-release && [ "${ID:-}" = kali ])
}

# link_files_into symlinks every regular file in directory $1 into directory $2.
link_files_into() {
	local src_dir=$1 dest_dir=$2 file
	mkdir -p "$dest_dir"
	for file in "$src_dir"/*; do
		if [ -f "$file" ]; then
			ln -s -f "$file" "$dest_dir/"
		fi
	done
}

# Dotfiles are symlinked so they are kept up-to-date when the repository is
# pulled.
link_zsh_config() {
	git -C "$CONFIG_DIR" submodule init
	git -C "$CONFIG_DIR" submodule update

	# Distributions such as Kali ship their own ~/.zshrc; keep it aside rather
	# than clobbering it.
	if [ -f ~/.zshrc ] && [ ! -L ~/.zshrc ]; then
		mv -f ~/.zshrc ~/.zshrc.bak
	fi
	ln -s -f "$CONFIG_DIR/zsh/sh_functions" ~/.sh_functions
	ln -s -f "$CONFIG_DIR/zsh/zshenv" ~/.zshenv
	ln -s -f "$CONFIG_DIR/zsh/zshrc" ~/.zshrc
}

# tpm and its plugins are cloned on the first run; later runs only prune
# plugins that tmux.conf no longer lists.
setup_tmux() {
	ln -s -f "$CONFIG_DIR/tmux/tmux.conf" ~/.tmux.conf
	if [ ! -d ~/.tmux/plugins/tpm ]; then
		mkdir -p ~/.tmux/plugins
		git clone https://github.com/tmux-plugins/tpm ~/.tmux/plugins/tpm
		~/.tmux/plugins/tpm/bin/install_plugins
	fi
	~/.tmux/plugins/tpm/bin/clean_plugins
}

# btop (system monitor).
link_btop_config() {
	mkdir -p ~/.config/btop
	ln -s -f "$CONFIG_DIR/misc/btop.conf" ~/.config/btop/btop.conf
}

# Configure git.
# TODO(rushy_panchal): This fails when PATH does not properly point to Homebrew, because it
# relies on a newer version of Git than MacOS installs.
link_git_config() {
	git config set --global --all --fixed-value --value="$CONFIG_DIR/git/gitconfig" include.path "$CONFIG_DIR/git/gitconfig"
	if command -v riff >/dev/null; then
		# Configure the 'riff' git differ.
		# See: https://github.com/walles/riff.
		git config set --global --all --fixed-value --value="$CONFIG_DIR/git/diffconfig" include.path "$CONFIG_DIR/git/diffconfig"
	fi
}

link_ghostty_config() {
	mkdir -p ~/.config
	if [ ! -L ~/.config/ghostty ]; then
		ln -s -f "$CONFIG_DIR/ghostty" ~/.config/ghostty
	fi
}

link_claude_config() {
	mkdir -p ~/.claude
	ln -s -f "$CONFIG_DIR/claude/settings.json" ~/.claude/settings.json
	ln -s -f "$CONFIG_DIR/claude/CLAUDE.md" ~/.claude/CLAUDE.md
	ln -s -f "$CONFIG_DIR/claude/statusline.sh" ~/.claude/statusline.sh
	link_files_into "$CONFIG_DIR/claude/commands" ~/.claude/commands
	link_files_into "$CONFIG_DIR/claude/agents" ~/.claude/agents
	link_files_into "$CONFIG_DIR/claude/guidelines" ~/.claude/guidelines

	# Prevent Claude from prompting on basic settings.
	if [ -f ~/.claude.json ]; then
		jq '.theme = "dark" | .hasCompletedOnboarding = true' ~/.claude.json >~/.claude.json.tmp && mv -f ~/.claude.json.tmp ~/.claude.json
	else
		echo '{"theme": "dark", "hasCompletedOnboarding": true}' >~/.claude.json
	fi
}

link_opencode_config() {
	mkdir -p ~/.config/opencode
	ln -s -f "$CONFIG_DIR/opencode/opencode.jsonc" ~/.config/opencode/opencode.jsonc
	ln -s -f "$CONFIG_DIR/claude/CLAUDE.md" ~/.config/opencode/AGENTS.md
	link_files_into "$CONFIG_DIR/opencode/agent" ~/.config/opencode/agent
	link_files_into "$CONFIG_DIR/claude/guidelines" ~/.config/opencode/guidelines
	link_files_into "$CONFIG_DIR/opencode/plugin" ~/.config/opencode/plugin
	link_files_into "$CONFIG_DIR/opencode/command" ~/.config/opencode/command
}

# Set INIT_DOOM=0 to skip Doom, whose first install takes several minutes.
init_doom() {
	if [ "${INIT_DOOM:-1}" = "1" ]; then
		"$SCRIPT_DIR/init-doom.sh"
	fi
}
