# dotfiles + NixOS flake

Stow-style dotfiles (`<app>/.config/<app>/…`) plus a NixOS flake (in `nix/`)
that builds a Niri Wayland desktop for a single laptop
(`nixosConfigurations.laptop`).

## Layout

- `nix/flake.nix` — inputs: nixos-unstable, home-manager (as NixOS module), niri-flake, hyprlogin
- `nix/hosts/common.nix` — everything shared between hosts
- `nix/hosts/laptop/` (systemd-boot) and `nix/hosts/vm/` (GRUB, BIOS) —
  bootloader + hostname + `hardware-configuration.nix` **placeholder** each
- `nix/modules/` — one module per settled subtree (greetd, niri, portals, waybar,
  swaync, idle/lock, fuzzel, env, HM wiring)
- `wallpapers/` — images shared by hyprlock (read from this path directly)
  and hyprlogin (copied to `/etc/backgrounds/` by `nix/modules/greetd.nix`,
  because the `greeter` user cannot read `/home`)
- `<app>/.config/<app>/…` — the verbatim configs ("Option A", no Nix rewrite):
  - **Hot-reload** (out-of-store symlinks, edit + reload, no rebuild):
    niri `config.kdl`, waybar `config.jsonc`/`style.css`/`colors.css`,
    swaync `style.css`, hyprlock `hyprlock.conf`
  - **Set-and-forget** (committed store symlinks, rebuild to change):
    hyprlogin `hyprlogin.conf` (`/etc/hyprlogin/hyprlogin.conf`, must be readable
    by `greeter`), swaync `config.json`, fuzzel

  hypridle has no separate dotfile: its timeouts and events are Nix options in
  `nix/modules/idle-lock.nix`, so every command it runs is a store path.

## Deploying on the laptop

One-liner on a fresh, already-running NixOS box (clone → hardware config →
rebuild `#laptop`, handling the git/flakes bootstrap gaps):

```
curl -sSL https://raw.githubusercontent.com/Iamsofunny/dotfiles/main/install.sh | bash
```

Or do it by hand:

1. Clone this repo to `~/dotfiles` — **required**, the hot-reload configs
   (niri, waybar, fish, kitty, swaync style) are out-of-store symlinks into
   this exact path; without it they dangle and the apps fall back to their
   defaults. If cloned elsewhere, adjust `repo` in `nix/modules/home.nix`.
2. Replace the placeholder hardware config:
   `sudo nixos-generate-config --show-hardware-config > nix/hosts/laptop/hardware-configuration.nix`
3. `sudo nixos-rebuild switch --flake ~/dotfiles/nix#laptop`

Same for the VM with `hosts/vm/hardware-configuration.nix` and `#vm`
(GRUB on `/dev/sda`, a SATA/IDE virtual disk — set `boot.loader.grub.device`
in `nix/hosts/vm/default.nix` to `/dev/vda` for a qemu/virtio disk).

No config.kdl edits are needed per machine: the Fedora-only starters
(`launch-waybar`, swaync) no-op on NixOS via an `/etc/NIXOS` guard.

The flake sits in a subdirectory of the git repo, so its references to the
config files at the repo root (`../../swaync/…` etc.) work — but only for
files git knows about. `git add` new configs before rebuilding, or the flake
won't see them.

Daemons run as systemd user services bound to `graphical-session.target`:
`journalctl --user -u waybar` / `swaync` / `hypridle` for debugging,
`systemctl --user restart <svc>` after config edits.

## Open items

- `hosts/laptop/hardware-configuration.nix` is a stub — must come from the
  real machine (step 2 above).
- hypridle timeouts (295/300/360 s: dim, lock, monitors off) are starter values — tune them in
  `nix/modules/idle-lock.nix`.
- swaync `style.css`/`config.json` and `fuzzel.ini` are minimal
  placeholders — paste in your real ones anytime.
