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

**[Explore the interactive casebook](examples/project-showcase/index.html)** or **[download the offline ZIP](examples/project-showcase.zip)**. To try the demos from GitHub, download and extract the ZIP, then open `index.html` in your browser. No installation is needed for the offline demos.

| Demo | What you can try |
| --- | --- |
| [Returns desk](examples/project-showcase/returns/index.html) | Compare the original register with the upgraded approval workflow. Submit a return as support, approve it as a supervisor, then receive it at the warehouse. |
| [SVG palette studio](examples/project-showcase/brand/index.html) | Change the circle and triangle colors, preview the mark, and download the current SVG. |
| [3D wedge workbench](examples/project-showcase/mesh/index.html) | Change the width, depth, or height, rotate the model, and export the resulting OBJ. |
| [Lighting cue editor](examples/project-showcase/cue/index.html) | Edit a script and step through its timestamped events, or introduce an invalid cue to see the error line. |
| [Recovery rehearsal](examples/project-showcase/recovery/index.html) | Pause a simulated validation and try to resume before reconciling the interrupted call. No container is started. |
| [SVG verdict inspector](examples/project-showcase/judge/lab.html) | Change a radius or add a transform to see where the original and repaired checkers disagree. |
| [Model post-training](examples/project-showcase/training/index.html) | Inspect recorded ticket-routing results offline, or submit your own ticket to compare the base model with its LoRA adapter. |

The [run comparison](examples/project-showcase/resources.html) lists iteration counts, model calls, token usage, and before-and-after results for each archived case. These figures describe the original runs, not the cost of browsing the demos.

**Live inference is optional.** Custom tickets require the original local checkpoints, a CUDA GPU with bfloat16 support, and the Python dependencies listed on the post-training page. The ZIP does not include model weights. From a configured checkout, run `python examples/project-showcase/training/serve_live.py`, then open the local URL printed by the server.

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
