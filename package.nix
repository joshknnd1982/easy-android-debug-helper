# Easy Android Debug Helper for Linux, as a Nix package:
#
#   pkgs.callPackage ./package.nix { }
#
# Everything it needs comes with it: adb and fastboot (android-tools), scrcpy
# and the small converters of Google's platform tools. Nothing is downloaded
# when it runs. The Windows program is not changed by this file.
{
  lib,
  stdenv,
  stdenvNoCC,
  fetchurl,
  python3,
  gtk3,
  android-tools,
  scrcpy,
  sqlite,
  libpng,
  pkg-config,
  xdg-utils,
  wrapGAppsHook3,
  makeDesktopItem,
  copyDesktopItems,
  desktop-file-utils,
  xvfb-run,
}:

let
  name = "easy-android-debug-helper";
  python = python3.withPackages (ps: [ ps.wxpython_4_3 ]);
  pythonForTests = python3.withPackages (ps: [
    ps.wxpython_4_3
    ps.pytest
  ]);

  # hprof-conv and etc1tool: two of Google's platform tools that android-tools
  # does not have. Four files of the Android Open Source Project, Apache-2.0.
  converters =
    let
      aosp =
        project: path: hash:
        fetchurl {
          name = baseNameOf path + ".b64";
          url = "https://android.googlesource.com/platform/${project}/+/refs/tags/android-15.0.0_r1/${path}?format=TEXT";
          sha256 = hash;
        };
    in
    stdenv.mkDerivation {
      pname = "android-converters";
      version = "15.0.0_r1";
      dontUnpack = true;
      nativeBuildInputs = [ pkg-config ];
      buildInputs = [ libpng ];
      buildPhase = ''
        runHook preBuild
        mkdir ETC1
        base64 -d ${aosp "dalvik" "tools/hprof-conv/HprofConv.c" "3e9d2e1a400ecd66ecc577f946b5e2495fd5b2b2baed6db910f7fe9debfe2c11"} > HprofConv.c
        base64 -d ${aosp "development" "tools/etc1tool/etc1tool.cpp" "29837c7442cb441f67ff104a7496422a96302fa8c3da46dcd067630cc4b13e3d"} > etc1tool.cpp
        base64 -d ${aosp "frameworks/native" "opengl/libs/ETC1/etc1.cpp" "4bb2663bca1a8ed36731b9ea644dce0088aab7e4673cab2d7836bd7b077e4d9f"} > etc1.cpp
        base64 -d ${aosp "frameworks/native" "opengl/include/ETC1/etc1.h" "ea900faa68f0fc7fa646e00a010db6648752dac98670ffdeae8cb9591a08a779"} > ETC1/etc1.h
        $CC -O2 -o hprof-conv HprofConv.c
        $CXX -O2 -I. -o etc1tool etc1tool.cpp etc1.cpp $(pkg-config --cflags --libs libpng)
        runHook postBuild
      '';
      installPhase = ''
        install -D -t $out/bin hprof-conv etc1tool
      '';
      meta.license = lib.licenses.asl20;
    };

  # the version is the program's own
  version = lib.head (
    lib.concatMap (line: lib.optionals (lib.hasPrefix "VERSION = " line) (builtins.match ''VERSION = "([0-9.]+)".*'' line)) (
      lib.splitString "\n" (builtins.readFile ./eadh/__init__.py)
    )
  );
in
stdenvNoCC.mkDerivation {
  pname = name;
  inherit version;

  # what the package is made from, and what its tests read
  src = lib.fileset.toSource {
    root = ./.;
    fileset = lib.fileset.unions [
      ./eadh
      ./tests
      ./tools
      ./docs
      ./linux/README.md
      ./linux/start.py
      ./linux/icons.py
      ./CHANGELOG.md
      ./LICENSE
      ./NEXT_PROMPT.md
      ./README.md
      ./THIRD_PARTY_NOTICES.txt
      ./claude.md
    ];
  };

  nativeBuildInputs = [
    wrapGAppsHook3
    copyDesktopItems
    desktop-file-utils
  ];
  buildInputs = [ gtk3 ];
  dontWrapGApps = true; # done below, for the one program there is
  dontBuild = true;

  # the two entries of the Windows start menu that start the program
  desktopItems = [
    (makeDesktopItem {
      inherit name;
      desktopName = "Easy Android Debug Helper";
      genericName = "Android device helper";
      comment = "Set up, control and repair Android phones and tablets from the PC, by keyboard and screen reader";
      exec = name;
      icon = name;
      categories = [
        "Utility"
        "Accessibility"
      ];
      keywords = [
        "android"
        "adb"
        "fastboot"
        "phone"
        "tablet"
        "talkback"
        "screen reader"
        "blind"
      ];
      startupWMClass = name;
    })
    (makeDesktopItem {
      name = "${name}-rescue";
      desktopName = "Android speech rescue";
      comment = "Brings speech back on a silent Android device as soon as it is connected";
      exec = "${name} --rescue-speech";
      icon = name;
      categories = [
        "Utility"
        "Accessibility"
      ];
      keywords = [
        "android"
        "talkback"
        "speech"
        "screen reader"
        "blind"
      ];
      startupWMClass = name;
    })
  ];

  installPhase = ''
    runHook preInstall
    share=$out/share/${name}
    doc=$out/share/doc/${name}
    tools=$out/libexec/${name}/platform-tools
    mkdir -p "$share" "$doc" "$tools"

    cp -r eadh linux/start.py "$share/"
    rm -r "$share/eadh/assets/nvda" # NVDA's client is for Windows
    ${python.interpreter} -m compileall -q --invalidation-mode unchecked-hash "$share"
    cp -r README.md CHANGELOG.md LICENSE THIRD_PARTY_NOTICES.txt docs "$doc/"
    install -D linux/README.md "$doc/linux/README.md"
    ${python.interpreter} -I linux/icons.py eadh/assets/app.ico "$out/share/icons" ${name}

    # one folder with Android's tools under Google's names, as on Windows
    ln -s ${lib.getExe' android-tools "adb"} ${lib.getExe' android-tools "fastboot"} "$tools/"
    ln -s ${lib.getExe' android-tools "mke2fs.android"} "$tools/mke2fs"
    ln -s ${lib.getExe' sqlite "sqlite3"} "$tools/"
    ln -s ${converters}/bin/* "$tools/"
    runHook postInstall
  '';

  preFixup = ''
    makeWrapper ${python.interpreter} "$out/bin/${name}" \
      "''${gappsWrapperArgs[@]}" \
      --add-flags "-I $out/share/${name}/start.py" \
      --set-default EADH_TOOLS_DIR "$out/libexec/${name}/platform-tools" \
      --suffix PATH : ${
        lib.makeBinPath [
          scrcpy
          xdg-utils
        ]
      }
  '';

  doInstallCheck = true;
  nativeInstallCheckInputs = [
    pythonForTests
    xvfb-run
  ];
  installCheckPhase = ''
    runHook preInstallCheck
    for entry in "$out"/share/applications/*.desktop; do desktop-file-validate "$entry"; done
    mkdir -p "$TMPDIR/home"
    export HOME=$TMPDIR/home

    # the program's own tests. Those of the windows need a desktop: .github/workflows/nix.yml
    python -m pytest -q -p no:cacheprovider --ignore tests/gui --ignore tests/test_real_tools.py tests

    # the installed program opens every page
    xvfb-run -a "$out/bin/${name}" --self-test "$TMPDIR/result.json" || { cat "$TMPDIR/result.json"; exit 1; }
    cat "$TMPDIR/result.json"
    for tool in adb fastboot mke2fs sqlite3 hprof-conv etc1tool; do test -x "$out/libexec/${name}/platform-tools/$tool"; done
    "$out/libexec/${name}/platform-tools/adb" version
    runHook postInstallCheck
  '';

  meta = {
    description = "Set up, control and repair Android phones and tablets from the PC, for blind people first";
    longDescription = ''
      Every command of Android's adb and fastboot in lists with plain words,
      setting up a screen reader and a voice on a device that does not speak,
      reading and using the device's screen from the PC, permissions,
      notifications, a check-up, repairs and more. Made for the keyboard and a
      screen reader; what happens is spoken by Linda or Orca.
    '';
    homepage = "https://github.com/joshknnd1982/easy-android-debug-helper";
    changelog = "https://github.com/joshknnd1982/easy-android-debug-helper/blob/main/CHANGELOG.md";
    license = lib.licenses.mit;
    mainProgram = name;
    platforms = lib.platforms.linux;
  };
}
