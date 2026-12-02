# AutoForgeRobot

AutoForgeRobot uses AI to propose code changes and accepts them only after they pass independent checks in containers. It supports application upgrades, digital artifact generation, and bounded repair of generated validators.

## Download

Installers for [v1.0.0](https://github.com/Brian98Z/AutoForgeRobot/releases/tag/v1.0.0) · [Latest release](https://github.com/Brian98Z/AutoForgeRobot/releases/latest)

| Platform | Installer | How to install |
| --- | --- | --- |
| Windows x64 | [Download `.exe`](https://github.com/Brian98Z/AutoForgeRobot/releases/download/v1.0.0/AutoForgeRobot-1.0.0-windows-x64-setup.exe) | Run the installer. Open the casebook from the Start menu. |
| Debian-compatible Linux amd64 | [Download `.deb`](https://github.com/Brian98Z/AutoForgeRobot/releases/download/v1.0.0/autoforgerobot_1.0.0-1_amd64.deb) | With Python 3.11+, run `sudo apt install ./autoforgerobot_1.0.0-1_amd64.deb`. Open the casebook at `/usr/share/autoforge/casebook/index.html`. |

The installers are **unsigned**. Verify them against [SHA256SUMS.txt](https://github.com/Brian98Z/AutoForgeRobot/releases/download/v1.0.0/SHA256SUMS.txt) before installation. GitHub’s automatically generated source archives are not installers. The release notes document build provenance and platform test coverage.

## Interactive demos

[Download the offline casebook ZIP](examples/project-showcase.zip), extract it, and open `index.html`. No installation is needed. The seven demos cover returns approvals, SVG editing and validation, 3D mesh generation, lighting cues, workflow recovery, and model post-training.

The [run comparison](examples/project-showcase/resources.html) shows recorded results and model usage. Optional live inference requires separate model checkpoints and a CUDA GPU with bfloat16 support; model weights are not bundled.

## Quick Start

From a source checkout, use Python 3.11+. Running application checks requires a Linux Docker or Podman engine and a trusted local Python image.

```sh
python autoforge/application_proposer.py --check-config
python autoforge/application_build.py --help
python autoforge/application_capabilities.py matrix
```

## Documentation

- [Status and verification](docs/STATUS.md): capabilities, packaging, and verified limits.
- [MCP integration](docs/MCP.md): configuration, CLI, and execution limits.

## License

See [LICENSE](LICENSE).
