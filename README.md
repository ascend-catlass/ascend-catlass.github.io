# Ascend CATLASS Python package index

This repository publishes the organization website and a static PEP 503 package
index backed by Wheel assets from `ascend-catlass/actions` releases. It provides
both `ascend-catlass` (the main package since the November 2026 rename) and
`ascend-catlass-dsl` (the legacy package name / compatibility shell).

Install the main package:

```bash
python -m pip install \
  --pre \
  --extra-index-url https://ascend-catlass.github.io/simple/ \
  ascend-catlass
```

For consumers that still use the legacy name:

```bash
python -m pip install --pre --extra-index-url https://ascend-catlass.github.io/simple/ ascend-catlass-dsl
```

The index is regenerated every 15 minutes and can also be deployed manually from
the **Deploy Python package index** workflow. Only non-draft release assets with
a valid GitHub-provided SHA256 digest are published. `ascend_catlass-*.whl`
assets appear under `/simple/ascend-catlass/`, while `ascend_catlass_dsl-*.whl`
assets appear under `/simple/ascend-catlass-dsl/`. Each project is listed only
when it has wheels; a build with neither project fails rather than publishing
an empty site. For duplicate filenames, the latest published release wins;
conflicting assets at the same publication order fail the build.

The site contains no Wheel binaries. Download links point to GitHub Release
assets, and each Simple API link carries its SHA256 hash.

To validate and generate the site locally:

```bash
python3 -m unittest discover -s tests -v
python3 scripts/build_index.py --output _site
```
