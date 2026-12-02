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

## Core Features

- **AI-assisted iteration:** inspect files, propose edits, and revise from validation feedback.
- **Reference reuse:** learn from local source and REA analysis with traceable provenance.
- **Independent checks:** validate the exact candidate in Docker or Podman and retain evidence; model claims do not decide acceptance.
- **Recoverable runs:** pause, resume, and steer without blindly repeating interrupted work.

## Quick Start

From a source checkout, use Python 3.11+. Running application checks requires a Linux Docker or Podman engine and a trusted local Python image. For OpenAI-compatible inference, set `AUTOFORGE_API_BASE`, `AUTOFORGE_MODEL`, and `AUTOFORGE_API_KEY` as required by your provider.

```sh
python autoforge/application_proposer.py --check-config
python autoforge/application_build.py --help
python autoforge/application_capabilities.py matrix
```

### Repair this checkout

Set `IMAGE` to the exact local Linux Python image ID. These commands show findings or a verified diff; add `--apply` only after review to write back.

```sh
python autoforge/self_repair.py fixtures/self_repair/native-paths --image "$IMAGE"
python autoforge/project_repair.py --scan
python autoforge/project_repair.py --image "$IMAGE"
```

- **Targeted repair:** provide `task.json` (module and goal), a trusted `main.py` probe, and an independent `contract.json`. Passing baselines skip inference. Reports and staged revisions go to `bootstrap-runs/self-repair-*`; passing probes cover only the stated behaviors.
- **Project repair:** install Ruff to find undefined or unbound names (`F821`/`F823`). Repair selects up to four modules with existing check scripts, then rescans and tests a private snapshot. Chain probes must preserve passing behavior and fix observed failures. `--scan --image "$IMAGE"` can run those probes without inference. Write-back is atomic per file, not across the whole set.
- **Provider:** project repair defaults to Astra via OMP (`AUTOFORGE_OMP` if not on PATH). Discovery needs no model credentials. Use `--transport api` for explicit OpenAI-compatible inference; there is no automatic fallback to Qwen.

## Code delivery by task contract

Choose the workflow that matches the acceptance contract. The model proposes or labels; the checks decide what can ship.

| Workflow | Acceptance |
| --- | --- |
| [`application_upgrade`](autoforge/application_upgrade.py) | Upgrade a JSON-lines app or verified parent pack. The same revision must pass inherited scenarios and the new requirement on shared request histories. |
| [`creative_iteration`](autoforge/creative_iteration.py) | Supply `brief.json`, `cases.json`, and a trusted `validate.py`. Run the generator in isolation; all cases must pass before `accepted/generator.py`, samples, and hashes are delivered. The model does not see private inputs or the validator. |
| [`judge_iteration`](autoforge/judge_iteration.py) | Generate a validator from a brief or `--goal` and challenge it in Docker. Supply trusted `--controls` or an `--exact-reference` for byte-unique outputs. Model-generated examples and references are evidence, not independent ground truth. Unresolved runs end in `HOLD`. |
| [`student_upgrade`](autoforge/student_upgrade.py) | Label training texts with the teacher, train a local CUDA bf16 LoRA, and compare the reloaded adapter with the base model on independent acceptance and regression sets. A GGUF inference file is not a training base. See the [routing fixture](fixtures/student_routing/spec.json). |

Use a fresh output directory for each run:

```sh
python autoforge/creative_iteration.py fixtures/creative/wedge wedge-run --image "$IMAGE" --allow-model
python autoforge/judge_iteration.py fixtures/judge_calibration/brief.json judge-run --image "$IMAGE" --allow-model --deliver
```

For semantic validators, use `fixtures/judge_calibration/shape_controls.py` for SVG/OBJ controls. Group variants by input so development and holdout do not overlap. Repairs are bounded, regressions roll back, and the final holdout is never used for repairs. Use `--artifact-format` when the format is fixed; `--diagnostic-index` informs repairs without changing the verdict.

## Code-based digital artifact generator

Run a Python source file with UTF-8 JSON on stdin and one artifact on stdout (binary via `sys.stdout.buffer`):

```sh
python autoforge/artifact_generate.py fixtures/generators/table.py fixtures/generators/table.json table.csv --image "$IMAGE" --validator fixtures/generators/table_validator.py
```

The generator runs offline with read-only source, a pinned image, and output and time limits. It does not overwrite existing files. A zero exit alone does not validate the artifact: a separate trusted `--validator` must exit zero and print `PASS`; without it, validation is `NOT_RUN`. Use `--expect-sha256` as an additional byte-identity check.

### Author, package and evaluate

```sh
python autoforge/artifact_author.py fixtures/generators/author_table.json fixtures/generators/private_table.json author-run --image "$IMAGE"
python autoforge/artifact_bundle.py fixtures/generators/bundle.json products.zip --image "$IMAGE"
python checks/artifact_evolution_trial.py paired-trial --image "$IMAGE"
```

- **Authoring:** Astra sees public goals and examples, not held-out inputs or validators. Only a candidate passing every private case becomes `accepted.py`; failed candidates stay separate.
- **Bundles:** validate every member and reject path collisions before writing the ZIP and its path, media type, size, and hash manifest. Output is local only.
- **Paired trials:** compare old and new generators on fresh tasks at equal model budgets. Report ties and failures; ties never qualify for promotion, and trials never deploy a generator.

## Repository Layout

| Path | Purpose |
| --- | --- |
| [`autoforge/`](autoforge/) | Controller, workflow CLI, sessions, budgets, and MCP client |
| [`checks/`](checks/), [`tests/`](tests/) | Verification and tests |
| [`docker/`](docker/) | Container harness, suite runner, and baseline capture |
| [`src/`](src/), [`universal/`](universal/) | Rust WASM sandbox and two-stack interpreter, Lean model, and benchmarks |
| [`fixtures/`](fixtures/), [`providers/`](providers/), [`examples/`](examples/) | Contracts, provider adapters, and demos |

## Packaging

Build the controller on the target OS with Python 3.11 and PyInstaller 6.22.3. Linux builds also need `binutils`; PyInstaller does not cross-compile.

```sh
python autoforge/build_exe.py
python autoforge/build_exe.py --mode onedir
```

The single-file build unpacks on each start; the `onedir` build runs from its extracted folder. [`package_release.py --help`](autoforge/package_release.py) describes the standalone binary/archive packager, not the published v1.0.0 installers. Browser acceptance needs the source installation, Playwright, and a browser; the frozen build excludes Playwright.

## Verification

```sh
python autoforge/application_capabilities.py verify
python checks/frozen_delivery_check.py dist/autoforge.exe
python checks/agent_stream_check.py
python checks/proposer_check.py
```

The frozen Windows smoke check covers loopback HTTP/SSE, response parsing, cancellation without leftover workers, and `agent_mcp --help`. It does not call a paid model or certify generated applications.

## Documentation

- [Status and verification](docs/STATUS.md): capabilities, packaging, and verified limits.
- [MCP integration](docs/MCP.md): configuration, CLI, and execution limits.

## License

See [LICENSE](LICENSE).
