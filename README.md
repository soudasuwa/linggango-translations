# Linggango Community Translations

Translation tooling for Linggango 6.6.9 on Minecraft 1.20.1 Forge.
The first target is Russian item and block names. Each additional language
uses its own Minecraft locale code.

## Make translation jobs

Use Python 3.10 or later. Run the scanner against the installed **client**
instance to include client-only mods. The scanner reads JARs as ZIP archives
and compares English and target-language JSON keys.

```sh
python tools/translate.py jobs \
  --mods /path/to/Linggango/mods \
  --assets /path/to/Linggango/kubejs \
  --namespace simplyswords --names-only \
  --jobs work/jobs
mkdir -p work/results
```

Omit `--namespace` to scan all namespaces. Omit `--names-only` to include
other standard language keys. Repeat `--assets` for directories that contain
an `assets/` folder, in load order. These layers take precedence over mod JARs.
The later layer wins when several layers define the same key. Inspect
`_report.json` for overrides, source repairs, read errors, and unresolved
conflicts. The scanner skips unresolved English conflicts for manual review. Key presence measures coverage. Review in-game text to check
translation quality and how the client loads assets.

The scanner groups jobs by namespace and sorts keys so related entries tend
to stay together. The defaults are 80 rows and roughly 8,000 characters per
job. A single longer string gets its own job. Job filenames include a hash
of the content, so unchanged jobs can reuse cached results across scans.
Use a fresh jobs directory for each scan and retain the results directory.

## Give jobs to a translator

Send one job at a time with the instructions in [tools/translator.md](tools/translator.md)
and any glossary terms relevant to that job. Each input row is
`[translation_key, English_text]`. The row's zero-based position is its ID.
Save the returned JSON under the same filename in `work/results/`.
The model only has to return IDs and translations. Use the same job files for
a subagent or a future API integration.

## Build and try the pack

```sh
python tools/translate.py build \
  --jobs work/jobs --results work/results \
  --output dist/linggango-translations.zip
```

Add `--allow-partial` to build a pilot from completed jobs. The builder checks
job hashes, row IDs, non-empty values, and common Minecraft placeholders,
formatting codes, and line breaks. Review the translation before distributing
the ZIP.

Copy the ZIP into the Linggango instance's `resourcepacks/` folder, enable it,
and select Russian in Minecraft's language menu. The ZIP only contains pack
metadata and target-locale dictionaries. Quest files, books, scripts, and
literal UI text require their own localization workflows.

Keep extracted source strings, intermediate jobs, and local builds in
`work/` and `dist/`. Check provenance and reuse terms before publishing
translation assets.
