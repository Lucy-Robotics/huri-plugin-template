# example

A HuRI module, built and tested on its own: you need `huri-core`, the curated
events (`huri-events`) and this repository, not the rest of HuRI, a GPU or a
running pipeline.

<!-- template:start -->
[![CI](https://github.com/Lucy-Robotics/huri-plugin-template/actions/workflows/ci.yml/badge.svg)](https://github.com/Lucy-Robotics/huri-plugin-template/actions/workflows/ci.yml)

## Starting a module from this template

1. On GitHub, click **Use this template** > **Create a new repository**
   (name it after your module, e.g. `servo`), then clone your new repository.
   Add the GitHub topic `huri-module` to it, so that `huri hub search` finds it.
2. Rename the template to your module, once, on that fresh clone:

   ```sh
   ./rename.sh servo                       # your module's name, lowercase
   ```

   It renames `example`/`Example` everywhere (package, events package, topic
   namespace, entry point, manifest, this README), leaves `LICENSE` and
   `.github/` alone, and removes what only the template needs: this section,
   `tests/test_template.py`, the ATP anomaly issue form
   (`.github/ISSUE_TEMPLATE/atp_anomaly.yml`) and the script itself. It
   refuses `huri` (the namespace of the curated events) and the name of a
   folder the repository already has (`events`, `tests`), and warns about the names of curated
   modules (`stt`, `tts`, `vad`, ...), which a server running both could not
   tell apart.
3. Commit, then follow the rest of this README.
<!-- template:end -->

## Installing and testing it

In a virtualenv, install HuRI's core and curated events, then the module with
its events, and test it:

```sh
python -m venv .venv && . .venv/bin/activate
python -m pip install \
  "huri-core[server] @ git+https://github.com/Lucy-Robotics/huri-core.git@<ref>" \
  "huri-events @ git+https://github.com/Lucy-Robotics/huri-modules.git@<ref>#subdirectory=packages/huri-events"
./install.sh                            # picks requirements-{cpu,nvidia,amd}.txt for this machine
pytest                                  # tests/ runs the module with huri_core.testing
```

`./install.sh --variant cpu|nvidia|amd` chooses the variant instead of probing
the machine. `requirements-<variant>.txt` pins what the package needs on that
hardware. The per-module `requirements-<variant>.<module>.txt` files apply only
to the curated packages under `huri-modules/packages`, through its
`install_local.sh`. For a plugin that provides several modules, give a heavy
module its own dependencies as an optional extra: declare it under
`[project.optional-dependencies]`, map it in `[tool.huri-modules.extras]`, and
set the matching registry `extra` key so that `huri hub install` builds
`<package>[<extra>]`.

`install.sh` installs with `python -m pip`, or `uv pip` in a virtualenv made by
`uv` without pip (set `PIP` to choose).

`<ref>` is a git ref of each repository, normally a release tag. The two
repositories have their own versions and tags (`huri-core` 0.5.0,
`huri-modules` 0.3.0, ...); pick a pair from the
compatibility table in the
[huri-modules README](https://github.com/Lucy-Robotics/huri-modules#readme).
CI does the same through `HURI_CORE_REF` and `HURI_MODULES_REF`
(`.github/workflows/ci.yml`), checks the style with `black`, `isort` and
`flake8` and the types with `mypy` (installed by the `dev` extra), and builds
the sdist and wheel of the module and of its events.

Point `[project.urls]` in `pyproject.toml` at your repository.

## What is in it

| Path | What it is |
|---|---|
| `example/module.py` | the module: a `Module` subclass with its input/output topics and `process()` |
| `example/huri_module.toml` | its manifest, read by HuRI's startup check and the hub |
| `pyproject.toml` | the `huri.modules` entry point (`example = ...`), the dependencies and the project URLs |
| `events/` | the events the module introduces, as their own light distribution (`example-events`) in their own topic namespace (`example.*`) — so a client can decode them without installing the module |
| `tests/` | the module tested alone (`ModuleHarness`), the checks the server runs at startup, and that the module imports without its model libraries |
| `requirements-{cpu,nvidia,amd}.txt`, `install.sh` | hardware-specific pins, and the script choosing them |
| `.github/workflows/ci.yml` | the same, on every push and pull request, against pinned `huri-core` and `huri-modules` refs, plus the build |

The concepts (modules, events, topics, manifests, the server's checks) are
described in the [huri-core README](https://github.com/Lucy-Robotics/huri-core#readme).

## The module and its events: two distributions, one repository

The module depends on `example-events`, which lives in `events/` and is on
no package index: pip finds it only when it is told where. So the module and
its events are installed **together, in one pip call**, as `install.sh` does
from a checkout. From GitHub, at a release tag:

```sh
python -m pip install \
  "example-events @ git+https://github.com/<org>/<repo>.git@<tag>#subdirectory=events" \
  "example @ git+https://github.com/<org>/<repo>.git@<tag>"
```

A client decoding `example.shout` installs only the events:

```sh
python -m pip install "example-events @ git+https://github.com/<org>/<repo>.git@<tag>#subdirectory=events"
```

## Using it in HuRI

Install the module and its events into the **server's** virtualenv, in one
pip call. For a server set up by huri-modules' `install.sh`:

```sh
cd huri-modules && source .huri-local/env.sh      # the server's virtualenv
python -m pip install /path/to/huri-module-example /path/to/huri-module-example/events
python -m pip list | grep '^huri-core '           # unchanged: the server's version
```

If pip changes the server's `huri-core`, the module's range doesn't match the
server: the server then refuses to start. Move the module's ranges (see
[Installing and testing it](#installing-and-testing-it)) rather than keep the
downgrade.

Installed on the server, the module is known by its entry point name. Enable
it in the server's allow-list, then restart the server:

```sh
HURI_MODULES=stt,tag,example ...        # the server's allow-list
```

With huri-modules' `install.sh`, the allow-list is `HURI_MODULES` in
`config/huri_local.generated.yaml`; restart with `.huri-local/stop.sh` then
`.huri-local/start.sh`. Re-running `install.sh` regenerates that file, so add
the module again afterwards. `GET /modules` on the server lists the module
once it is enabled.

```yaml
# client config
modules:
  example: { name: example, args: { exclamations: 2 } }
subscribe: [example.shout]
```

## When the module moves hardware

Set `requires = { actuation = true }` in the manifest (and `actuation = True` on
the class). The server then refuses to load it unless its operator lists it in
`HURI_ACTUATION_MODULES` as well as `HURI_MODULES`; document the module's
limits (ranges, rates) in this README.

## When the module needs a model

Run the model as a Ray Serve deployment and make the module a
`ModuleWithHandle` (`_handle_cls = YourDeployment`), calling
`await self._handle.method.remote(...)`; in tests, `LocalHandle(fake)` stands in
for the deployment. Import heavy libraries (torch, ...) inside the deployment,
not at module level: the server imports every enabled module to build the app.
List them in `MODEL_LIBRARIES` (`tests/test_model_imports.py`): the test
fails if `module.py` imports one of them when it is imported.
[`packages/huri-module-stt`](https://github.com/Lucy-Robotics/huri-modules/tree/main/packages/huri-module-stt)
in huri-modules is a complete reference.

## Getting it listed

Tag the repository with the GitHub topic `huri-module` to be found by
`huri hub search`. The hub is not part of `huri-core`: it is the `huri-hub`
package of huri-modules, a plugin of `huri` (the `"huri.commands"` entry-point
group of `huri-core`), installed with

```sh
python -m pip install "huri-hub @ git+https://github.com/Lucy-Robotics/huri-modules.git@<ref>#subdirectory=packages/huri-hub"
huri hub search example
```

Until your module is verified, `huri hub install` installs it only when asked
explicitly (`--community`, or by URL); or install it with its events by hand,
as shown above.

To be listed as verified, open a pull request to
[huri-modules](https://github.com/Lucy-Robotics/huri-modules) adding an entry to
its `registry.toml` (see its
[ACCEPTANCE.md](https://github.com/Lucy-Robotics/huri-modules/blob/main/ACCEPTANCE.md)).
A verified third-party module is pinned there at a release tag of your
repository, as a git submodule (`modules/<name>`), so tag your releases. The
entry also names the `events/` directory:

```toml
[[module]]
name = "example"
source = { git = "https://github.com/<org>/<repo>", tag = "<tag>", submodule = "modules/example", events = "events" }
```

so that `huri hub install` (from the tag) and huri-modules' CI (from the
reviewed submodule) install `events/` and the module in one pip call.

HuRI as a whole — what it is, how the repositories fit together — is presented
in the [HuRI ecosystem](https://github.com/Lucy-Robotics/huri-core#huri-ecosystem)
section of huri-core's README.
