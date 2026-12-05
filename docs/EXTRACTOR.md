# Standalone SDF extractor

## Install and launch

On Windows run launch_extractor.cmd. Python 3.10+ is supported; preferably standard CPython 3.14 or newer. Setup creates a private environment under %LOCALAPPDATA%\SnowdropTools\extractor-venv, outside the Steam installation, with PySide6-Essentials and Pillow; Python 3.10–3.13 also need the zstandard binary wheel. No Qt Addons, WebEngine, PDF, compiler or Blender dependency. Healthy launches do not invoke pip.

On other platforms, install requirements-extractor.txt with `python -m pip install --only-binary=:all: -r requirements-extractor.txt` inside a virtual environment, then run `python sdf_browser.py`.

## Normal workflow

1. Browse to the local sdf.sdftoc; the adjacent directory is the default archive root. Keep the original archive parts together and unpack archives before opening.
2. Search a character name in the default grouped Characters view. Search terms may be in any order; character labels come from native folder names, not localized names.
3. Double-click for the main character or choose models explicitly for variants. One clear main family and same-directory hair/clothes companions are recognized using observed naming conventions; ambiguous families require explicit selection.
4. Review the extraction plan. Other model variants remain unchecked by default in character mode; related non-model files are suggestions. Check all available overrides the default. Don't import incompatible costumes together. Include animations only when wanted.
5. Choose highest-mip DDS (default), full-mip DDS or highest-mip PNG. Provisional BC1 is an explicit option. Missing or unsupported resources remain listed. Extract to a writable directory outside the game installation if possible.
6. Open output folder and import the chosen MMB files using the installed Blender addon **from the same revision**. Set the character texture directory and optional native visuals graph/resource root.

Named models hides map paths; All models, other formats and All resources expose the raw catalogue. Raw results paginate, 100 per page. Hover over entries or copy archive details/reports for full archive names, chunk offsets, sizes and availability. Availability is a file/range check, not proof of format compatibility.

## Outputs and repeat extraction

Original native paths are retained; PNG replaces DDS suffix only in PNG mode. Existing identical files are verified against fresh extraction and counted as already present. Different existing files are kept unchanged and reported as conflicts; choose a new output folder for another revision or texture mode. No files are silently overwritten. The manifest records paths, selection, diagnostic, hashes and extraction/reuse status.

Build resource database is enabled by default. The optional SQLite database stores selected payloads, source records and candidate dependencies, including verified existing outputs. Initialization failure warns and falls back to ordinary extraction. A broken/unwritable output folder still prevents writing. [Database contract](RESOURCE_DATABASE.md).

## Troubleshooting

| Symptom | Action |
|---|---|
| QtCore DLL load failure | Run the current launcher, which installs outside Steam and attempts repair. If it still fails, inspect printed DLL diagnostics and repair the [Microsoft Visual C++ Redistributable](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist) for your Python architecture if needed. Run launch_extractor.cmd --repair to retry package setup. |
| unable to open database file | Use a writable output directory; the current catalogue uses in-memory SQLite temporary storage and optional database failures no longer block ordinary extraction. |
| output already exists | Update extractor; identical files are now verified and reused, conflicts are preserved. |
| invalid optional flag in Blender | Update and reinstall the addon itself (not just the extractor), then restart Blender. The multicolor header fix is in v0.50.1. |
| Missing archives / unsupported data | Copy the archive report and send it with the exact failing model and Blender error. |

## Scope

Observed WEST v43 raw/codec 19 and STF2 layouts. Folder/name and BV2/Juice path references are candidates, not proven runtime relationships. Discovery budgets: 512 graph attempts, 64 MiB, depth 16 and 5,000 resources. Exact identity preferred; ambiguous casefold references unresolved. Cancellation is cooperative; completed files remain. No game content shipped. No automatic game discovery, full persistent catalogue, thumbnail rendering or Blender-native archive browser yet.

Evidence: [initial real TOC validation](../research/sdf_extractor_validation.md), [v0.49 native report](../research/local_validation_v049.md), [Rayman 11](../research/rayman11_validation.md). A user successfully opened the grouped Windows browser and reported successful import after updating the Blender addon. This does not independently validate every launcher/backend repair. [Earlier detailed troubleshooting and development log](https://github.com/s-ilent/io_snowdrop/blob/e37776888c6aaa906e660830fb05c53491415dca/docs/EXTRACTOR.md).
