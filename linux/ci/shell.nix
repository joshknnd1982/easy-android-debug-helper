# What the tests on GitHub Actions need (.github/workflows/nix.yml): the
# program's Python with pytest, Android's tools, and a small desktop without a
# screen, with an accessibility bus and Orca.
{ pkgs ? import <nixpkgs> { } }:

let
  python = pkgs.python3.withPackages (ps: [
    ps.wxpython_4_3
    ps.pytest
    ps.pygobject3 # reads the windows of the program from outside
  ]);
  schemas = p: "${p}/share/gsettings-schemas/${p.name}";
in
pkgs.mkShellNoCC {
  packages = [
    python
    pkgs.android-tools
    pkgs.sqlite
    pkgs.speechd
    pkgs.xvfb-run
    pkgs.xorg-server
    pkgs.xdotool
    pkgs.xprop
    pkgs.xclip
    pkgs.dbus
    pkgs.marco # the window manager of Sona's desktop
    pkgs.mate-terminal
    pkgs.orca
    pkgs.at-spi2-core
    pkgs.glib
    pkgs.xdg-utils
    pkgs.procps
  ];
  shellHook = ''
    export XDG_DATA_DIRS=${schemas pkgs.marco}:${schemas pkgs.mate-terminal}:${schemas pkgs.gtk3}:${schemas pkgs.gsettings-desktop-schemas}:''${XDG_DATA_DIRS:-/usr/share}
    export GI_TYPELIB_PATH=${
      pkgs.lib.makeSearchPath "lib/girepository-1.0" [
        pkgs.at-spi2-core
        pkgs.glib.out
        pkgs.gobject-introspection-unwrapped
      ]
    }
    export DBUS_SESSION_CONF=${pkgs.dbus}/share/dbus-1/session.conf
  '';
}
