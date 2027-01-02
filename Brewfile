# Terminal
brew "zsh"
brew "tmux"
# Eternal Terminal: `et <server>` is an SSH session that picks up by itself after
# the Mac sleeps or changes network. components/eternal-terminal is its server.
brew "et"
cask "ghostty"

# Window management
cask "rectangle"

# Keep the machine awake on demand
tap "panchr/tap", trusted: true
cask "panchr/tap/espresso"

# Terminal utilities
brew "tree"
brew "yazi"
brew "vnstat"
brew "telnet"
brew "watch"
brew "grep"
brew "btop"
brew "ripgrep"
brew "rsync"
brew "yq"
brew "jq"
brew "noti"
brew "fzf"
brew "fd"
brew "bat"
brew "riff"
brew "moor"
brew "prettier"
brew "mise"
brew "asciinema"
brew "hyperfine"
brew "aria2"

# YubiKey
brew "ykman"
cask "yubico-authenticator"

# Browser
cask "google-chrome"

# Passwords: the app, and bw, its command line
cask "bitwarden"
brew "bitwarden-cli"

# SSH keys behind Touch ID, in the Mac's Secure Enclave
cask "secretive"

# Git
brew "gh"
brew "git"
brew "git-filter-repo"

# Issue tracking. The formula lives in the ledger repo rather than a
# homebrew-ledger repo, so the tap needs its URL. Use the full name, since
# homebrew-core's "ledger" is an accounting tool.
tap "panchr/ledger", "https://github.com/panchr/ledger", trusted: true
brew "panchr/ledger/ledger"

# Emacs
tap "d12frosted/emacs-plus", trusted: true
brew "d12frosted/emacs-plus/emacs-plus@30"

# emacs-plus@30 declares libjpeg as build-only, but the built binary links against
# it at runtime. Brew therefore considers it removable and autoremove drops it,
# leaving Emacs unable to start. Pin it explicitly so it survives cleanup.
brew "jpeg"
# Runtime deps of emacs-plus@30 that went missing alongside jpeg.
brew "gcc"
brew "libgccjit"
brew "isl"
brew "mpfr"
brew "libmpc"
brew "tree-sitter@0.25"

# Agentic coding tools
cask "claude-code@latest"
cask "claude"
brew "opencode"
cask "codex"
tap "allthingsclaude/battery", trusted: true
cask "allthingsclaude/battery/claude-battery"

# Python
brew "openssl"
brew "readline"
brew "sqlite3"
brew "xz"
brew "zlib"

# Languages
brew "bazelisk"
brew "buildifier"
brew "clang-format"
brew "shellcheck"
brew "shfmt"
brew "llvm"
brew "xcodegen"

# Containers
brew "podman"
brew "podman-compose"

# Games, streamed from the home server, where Moonshine serves them
cask "moonlight"

# Misc
brew "awscli"
brew "binwalk"
brew "findutils"
brew "coreutils"
brew "gnutls"
brew "gnupg"
brew "ffmpeg"
brew "imagemagick"
brew "openssh"
brew "pinentry-mac"
cask "utm"
cask "etcher"
