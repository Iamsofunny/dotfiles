{ pkgs, ... }:

{
  programs.niri.enable = true;

  programs.niri.package = pkgs.niri;

  environment.systemPackages = with pkgs; [
    wl-clipboard
    wl-mirror # output mirroring: niri has no built-in mirror
  ];
}
