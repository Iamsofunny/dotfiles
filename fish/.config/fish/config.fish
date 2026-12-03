set fish_greeting
set -gx EDITOR micro

if status is-interactive
    zoxide init fish | source

    ls
end
