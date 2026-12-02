# AutoForgeRobot

An AI-driven code iteration toolkit that turns goals and reference code into editable, verifiable candidates.
The controller drives a model tool loop, but acceptance always comes from its own checks, real container
execution and immutable evidence — never from the model's claims.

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

- **AI tool loop** — read files, edit code, validate changes, and improve from feedback.
- **Reference learning** — reuse local source and REA analysis with traceable origins.
- **Independent validation** — verify the exact code snapshot instead of trusting the model.
- **Controlled execution** — run application checks through a Docker/Podman adapter.
- **Recoverable workflows** — pause, resume and steer candidate iterations without repeating work.

## Quick Start

Requires Python 3.11+; application execution requires a Linux Docker/Podman engine and a trusted local
Python image. Configure an OpenAI-compatible model with `AUTOFORGE_API_BASE`, `AUTOFORGE_MODEL` and
`AUTOFORGE_API_KEY` when required.

```bash
python autoforge/application_proposer.py --check-config
python autoforge/application_build.py --help
python autoforge/application_capabilities.py matrix
```

To repair AutoForge's own source from a checkout, configure the model above and run:

```bash
python autoforge/self_repair.py fixtures/self_repair/native-paths --image sha256:<local-python-image-id> --apply
```

Each task directory supplies `task.json` (`module`, `goal`), a trusted JSON-lines probe `main.py`, and
its independent `contract.json`. Only the selected module, goal and validator diagnostics go to the
model. Passing baselines skip inference. Omit `--apply` for a diff without changing the checkout;
reports and staged revisions are under `bootstrap-runs/self-repair-*`. A passing probe covers only
the specified behaviors; review the diff before using `--apply` for a security-sensitive module.

For automatic target selection, install Ruff on PATH and run `python autoforge/project_repair.py --scan`.
The scanner checks first-party Python sources for undefined/unbound names (F821/F823); generated
artifacts and runtimes are excluded. `python autoforge/project_repair.py --image sha256:<id> --apply`
selects up to four affected controller modules with matching `checks/<module>_check.py` scripts.
The model proposes one multi-file edit set. The controller rescans a private snapshot and runs the
unchanged module checks in Docker before writing anything back. Unselected findings stay in the report;
omit `--apply` for a verified diff. Per-file replacements are atomic, not crash-atomic as a group.

Project repair defaults to `abmatrix/gpt-6.2-astra` via the locally configured OMP CLI (set
`AUTOFORGE_OMP` to the executable if it is not on PATH). Inference uses the configured provider,
not local weights. Only patch context is supplied; OMP runs in an empty directory with tools off.
Provider failure does not fall back to Qwen. Use `--transport api` explicitly for the older
OpenAI-compatible environment configuration. Discovery alone never needs model credentials.

`--scan --image <id>` also executes `checks/chain_<consumer>_check.py` probes in Docker without a model.
Repair runs use these probes automatically. Each reports the consumer function, call edge and expected
versus observed values, with exit code 1 for a mismatch. Invalid evidence stops the run. The model
sees the failing consumer and observations, not an editable test. Every candidate must preserve the
passing chain cases as well as repair the failing ones. The bundled probe checks the actual project
transaction check's subprocess output and the capability aggregator's per-check verdict.

## Code delivery by task contract

The configured provider is the proposal and labeling engine, not the acceptance judge. Select the target independently:

- `application_upgrade`: upgrade an existing JSON-lines app or a verified parent pack. Inherited regression scenarios and the new requirement must agree on shared request histories and pass on the same revision.
- `creative_iteration`: generate a program, run it on frozen examples in an isolated Python container, and independently validate the artifacts. Provide a directory with `brief.json` (goal and public example), `cases.json` (input, sample filename, public criterion per case), and a trusted `validate.py` that reads the input on stdin and `/candidate/artifact.bin`, prints `PASS` and exits zero on success. The model sees the brief, criteria and bounded failure messages, not the validator or private inputs. Only a single revision passing every case supplies `accepted/generator.py`, its samples and hash manifest. Source-checkout example:

  ```sh
  python autoforge/creative_iteration.py fixtures/creative/wedge NEW_OUTPUT --image sha256:<local-python-image-id> --allow-model
  ```

  `fixtures/creative/logo`, `wedge`, and `cue` cover vector graphics, parametric mesh code and a lighting-language interpreter. These checks establish specified geometry or semantics, not general aesthetics or language correctness.
- `judge_iteration`: from a brief file or `--goal`, the preset provider drafts behavioral criteria, test inputs and a Python validator. AutoForge challenges it in Docker. For byte-unique text tasks without a supplied oracle, separate model contexts supply contrasting examples and an executable reference; they must agree in actual executions, including on unseen inputs. This is model-assisted evidence, not independent ground truth. Preconfigured `--controls` or `--exact-reference` can instead supply independent evidence. False accepts, false rejects and invalid verdicts prevent delivery. No runtime human approval step.

  Without a trusted anchor, a blind provider call can supply contrasting examples. On ambiguity or failure the preset provider supplies supplemental information: missing facts, a reproducible check and an observable signal. Its suggestions are recorded, not treated as external facts or executed as host commands. Unresolved runs terminate `HOLD` without publishing or waiting for an operator.

  With four or more distinct contrasting inputs, all variants of an input stay together; alternate SHA-256-sorted groups are reserved for final verification. Exact-output judges get one development repair. Semantic judges automatically revise one local code block per attempt (`--local-repairs`, default 8, maximum 16). Each changed candidate is tested on the entire development split; regressions are rolled back, and `repair-trace.json` records patches and outcomes. Only a perfect development revision gets a single held-out query. Any private error is terminal; smaller suites retain the one-shot gate.
  Three consecutive semantic repair requests without a gain in correct development verdicts stop the run early, including invalid, duplicate and rolled-back proposals. Neither this stop nor budget exhaustion opens the holdout, invokes further model advice, or starts another run. The delivery generator has a separate bounded `--rounds` budget.

  ```sh
  python autoforge/judge_iteration.py fixtures/judge_calibration/brief.json NEW_OUTPUT --image sha256:<local-python-image-id> --allow-model --deliver
  ```

  For non-unique formats, specify `"representation":"semantic"` in the control suite: each of at least four input groups needs two different valid artifact encodings plus a negative. `python fixtures/judge_calibration/shape_controls.py NEW_CONTROLS` builds SVG Beacon and OBJ wedge controls; use `fixtures/creative/{logo,wedge}/brief.json` with the corresponding `--controls NEW_CONTROLS/{logo,wedge}.json`. Only the brief and structural guidance go to the judge author, not the labeled files.
  Use `--artifact-format svg` or `--artifact-format obj` when the public requirement already fixes the output format; the planner then cannot silently choose a different extension.
  Pass the matching `--diagnostic-index NEW_CONTROLS/{logo,wedge}-index.json` to report missed development classes to the repair model. For rejected valid encodings it can also receive checker line numbers from isolated diagnostic replays. Neither diagnostic replays nor index annotations vote on qualification; the holdout is never used for repair.

- `student_upgrade`: `label` sends only training texts and label definitions to the configured teacher; `train` fits a local CUDA bf16 causal LM LoRA for constrained label classification and evaluates the reloaded adapter against the original student. Supply independent acceptance and regression texts. `fixtures/student_routing/spec.json` is a small example, not a general LLM benchmark. Run `student_upgrade.py label --help` and `train --help` for arguments. A GGUF inference file alone is not a supported training base.

## Code-based digital artifact generator

From a source checkout with a locally installed, trusted Linux Python image:

```powershell
$image = docker image inspect python:3.12-slim --format '{{.Id}}'
python autoforge/artifact_generate.py fixtures/generators/table.py fixtures/generators/table.json table.csv --image $image --validator fixtures/generators/table_validator.py
python autoforge/artifact_generate.py fixtures/generators/gradient.py fixtures/generators/gradient.json gradient.pgm --image $image --validator fixtures/generators/gradient_validator.py
```

The interface is one Python file, one UTF-8 JSON document on stdin, and one artifact on stdout.
Use `sys.stdout.buffer.write(...)` for binary data. No per-format registration, model call, or
Turing-machine description is required. Only the source copy is mounted, read-only and offline;
dependencies must already be in the pinned image. The controller limits stdout to 1 MiB and
wall time to 10 seconds by default (`--timeout 1..60`). Use `--expect-sha256` to require known
bytes before publication. A zero exit alone does not certify format validity or user intent.
Existing destinations are never replaced; the output volume must support hard links.

With `--validator`, the operator's checker runs in a second read-only, offline container using the
same image. It receives the original JSON on stdin and reads the proposed bytes at `/candidate/artifact.bin`.
Only exit 0 plus stdout `PASS` (surrounding whitespace allowed) accepts the artifact. Each container has
its own time limit. The report records validator identity and `PASS`; omission records `NOT_RUN`.
`--expect-sha256` and the independent validator are cumulative, not alternatives when both are supplied.

### Author, package and evaluate

```powershell
$env:AUTOFORGE_OMP = 'F:\OMP\omp.exe' # or install omp on PATH
python autoforge/artifact_author.py fixtures/generators/author_table.json fixtures/generators/private_table.json author-run --image $image
python autoforge/artifact_bundle.py fixtures/generators/bundle.json products.zip --image $image
python checks/artifact_evolution_trial.py paired-trial --image $image
```

Use fresh output paths. The author sends only the public goal and examples to Astra, snapshots private
inputs and validators before inference, and writes `accepted.py` only after all private cases pass.
Failed candidates remain under the run directory. Bundle recipes are operator inputs: each member
names a source, input, validator, archive path and media type. All members must pass before the
manifest and files become visible in one ZIP. Local publication only, no network distribution.
The live trial makes one Astra call per task/version and compares exact hidden bytes. A tie does not
qualify for promotion; no trial automatically replaces a deployed generator.

### Implemented roadmap and acceptance criteria

1. **Single-file generator (current):** one CLI generates CSV and a binary grayscale image;
   compare contents independently and reject partial, oversized, timed-out or mismatched output.
2. **Artifact acceptance:** give a trusted validator the proposed bytes before publication.
   Test structurally valid but semantically wrong CSV and malformed image data; neither may publish.
3. **Astra authoring:** from a goal and public examples, propose generator code rather than a final
   blob. Freeze held-out inputs and validators before inference; require success on changed inputs,
   store source, image ID and per-case evidence, and keep failed candidates separate.
4. **Artifact bundles:** add a manifest of paths, media types, byte counts and digests. Validate
   every member before committing the bundle; path collisions or a failed member leave no publication.
5. **Self-improvement:** compare old and new generators on fresh paired tasks at equal Astra budgets.
   Report ties and failures; do not promote on training examples or claim generality from one format.

## Download

Current release: `v0.1.2` — see [latest release](https://github.com/Brian98Z/AutoForgeRobot/releases/latest)
and verify every file against the attached `SHA256SUMS.txt`. Packages are **unsigned**.

| Platform | Single file | Folder |
| --- | --- | --- |
| Windows x64 | `autoforge-0.1.2-windows-x64.exe` | `...-windows-x64-onedir.zip` |
| Linux x64 | `autoforge-0.1.2-linux-x64.tar.gz` | `...-linux-x64-onedir.tar.gz` |

The single-file builds unpack their payload on every start; the onedir builds are extracted once and run
without unpacking. GitHub's auto-generated Source code archives are not installers.

## Repository Layout

| Path | Purpose |
| --- | --- |
| `autoforge/` | Controller modules: specification, planning, building, quality, delivery, release gates, agent tool loop, sessions, budgets and MCP client |
| `checks/` | Verification scripts; `autoforge/application_capabilities.py verify` runs the curated suite |
| `docker/` | Container iteration harness: compose topology, suite runner, baseline capture |
| `universal/` | Two-stack interpreter, Lean model, benchmark and resilience evidence |
| `src/` | Rust sandbox (WASM execution, signed envelopes, durable state) |
| `fixtures/`, `providers/`, `examples/`, `tests/` | Contracts, adapters, examples and test fixtures |
| `docs/STATUS.md` | Full status, release evidence and limitation ledger |

## Packaging

```bash
python autoforge/build_exe.py                 # onefile -> dist/autoforge.exe
python autoforge/build_exe.py --mode onedir   # onedir  -> dist-onedir/autoforge/
python autoforge/package_release.py --platform windows --version 0.1.2
```

PyInstaller cannot cross-compile; Linux packages are built inside a Python 3.11 image that also carries
`binutils`:

```bash
docker run --rm -v "$PWD:/w" -w /w python:3.11-slim bash -lc \
  "apt-get update -qq && apt-get install -y -qq --no-install-recommends binutils && pip install -q pyinstaller==6.22.3 && \
   python autoforge/build_exe.py --mode onefile --dist dist-linux && \
   python autoforge/build_exe.py --mode onedir  --dist dist-linux"
```

Playwright is excluded from the frozen build: browser acceptance needs the Python source installation with
Playwright and an installed browser.

## Verification

```bash
python checks/frozen_delivery_check.py dist/autoforge.exe
python checks/agent_stream_check.py
python checks/proposer_check.py
```

`frozen_delivery_check.py` exercises real spawned HTTP/SSE workers, response parsing, cancellation with zero
leftover children and `agent_mcp --help` against a deterministic loopback provider. It does not call a paid
model and does not certify generated applications.

## License

See [LICENSE](LICENSE).
