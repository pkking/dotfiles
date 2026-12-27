export PATH=$PATH:$HOME/.local/bin:$HOME/.nix-profile/bin
# mise
#eval "$(mise activate bash --shims)"
if command -v mise >/dev/null 2>&1; then
    eval "$(mise activate bash)"
fi
# homebrew
if command -v brew >/dev/null 2>&1; then
    eval "$(brew shellenv)"
elif [ -x /home/linuxbrew/.linuxbrew/bin/brew ]; then
    eval "$(/home/linuxbrew/.linuxbrew/bin/brew shellenv)"
fi

if command -v nvim >/dev/null 2>&1; then
    alias vi='nvim'
    alias vim='nvim'
    export EDITOR='nvim'
else
    export EDITOR='vi'
fi
# starship
if command -v starship >/dev/null 2>&1; then
    eval "$(starship init bash)"
fi

