{
  description = "Norish development environment";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixpkgs-unstable";
    flake-utils.url = "github:numtide/flake-utils";
  };

  outputs =
    {
      nixpkgs,
      flake-utils,
      ...
    }:
    flake-utils.lib.eachSystem
      [
        "aarch64-darwin"
        "x86_64-darwin"
        "x86_64-linux"
        "aarch64-linux"
      ]
      (
        system:
        let
          pkgs = nixpkgs.legacyPackages.${system};
          # .python-version pins the parser's Python; uv uses this one instead of downloading its own.
          python = pkgs.python315;
        in
        {
          devShells.default = pkgs.mkShell {
            packages = [
              # .nvmrc pins Node 26. pnpm switches itself to package.json's packageManager pin,
              # so the nixpkgs pnpm is only the bootstrap.
              pkgs.nodejs_26
              pkgs.pnpm

              # The recipe parser (apps/parser-api) and yt-dlp.
              pkgs.uv
              python

              # getFfmpegPath() prefers ffmpeg on PATH over ffmpeg-static's downloaded binary,
              # which is dynamically linked and won't run on NixOS.
              pkgs.ffmpeg

              # Postgres 17 and Valkey run in Docker (`pnpm run docker:up`); these are their clients.
              pkgs.postgresql_17
              pkgs.valkey

              pkgs.openssl
              pkgs.git
              pkgs.watchman
            ];

            env = {
              UV_PYTHON = "${python}/bin/python3.15";
              UV_PYTHON_DOWNLOADS = "never";
            };

            # Only for an interactive shell, so `nix develop -c <cmd>` output stays clean.
            shellHook = ''
              if [[ $- == *i* ]]; then
                echo "norish dev shell: node $(node --version), uv $(uv --version | cut -d' ' -f2), $(python3.15 --version)"
                echo "Not provided here: the Docker daemon, Xcode and the Android SDK."
                echo "Next: pnpm install && pnpm run docker:up && pnpm dev"
              fi
            '';
          };

          formatter = pkgs.nixfmt-rfc-style;
        }
      );
}
