#!/usr/bin/env python3
"""Generate compact offline translation jobs and build a Minecraft resource pack."""
import argparse
from collections import defaultdict
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import sys
from zipfile import ZIP_DEFLATED, BadZipFile, ZipFile, ZipInfo

LANG_PATH = re.compile(r"assets/([a-z0-9_.-]+)/lang/([a-z]{2}_[a-z]{2})\.json")
LOCALE = re.compile(r"[a-z]{2}_[a-z]{2}")
TOKENS = re.compile(
    r"%(?:\d+\$)?\d*(?:\.\d+)?[sdif]|%%"
    r"|§[0-9a-fk-orx]|\{\{[^{}]+\}\}|\n|\t",
    re.IGNORECASE,
)


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def decode(raw):
    return json.loads(raw, object_pairs_hook=unique_object)


def dump(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n"


def read_json(path):
    return decode(path.read_text(encoding="utf-8-sig"))


def write_json(path, value):
    path.write_text(dump(value), encoding="utf-8")


def scan_archive(archive, label, prefix, accept, issues, depth=0):
    for entry in sorted(archive.namelist()):
        if not entry.startswith(prefix):
            continue
        path = entry[len(prefix):]
        if LANG_PATH.fullmatch(path):
            accept(path, lambda: archive.read(entry), f"{label}!{entry}")
        elif depth < 2 and path.startswith("META-INF/jarjar/") and path.endswith(".jar"):
            try:
                with ZipFile(io.BytesIO(archive.read(entry))) as nested:
                    scan_archive(nested, f"{label}!{entry}", "", accept, issues, depth + 1)
            except (BadZipFile, OSError, RuntimeError) as error:
                issues.append(f"{label}!{entry}: {error}")


def create_jobs(args):
    locales = {"en_us", args.locale}
    dictionaries = defaultdict(dict)
    issues = []
    collisions = set()
    overrides = set()
    repairs = []

    def accept(path, load, label, *, is_overlay=False):
        namespace, locale = LANG_PATH.fullmatch(path).groups()
        if locale not in locales or (args.namespace and namespace not in args.namespace):
            return
        try:
            raw = load().decode("utf-8-sig")
            try:
                entries = json.loads(raw)
            except json.JSONDecodeError:
                if path == "assets/cheaprd/lang/en_us.json" and raw.count('RAM!""",') == 1:
                    fixed = raw.replace('RAM!""",', 'RAM!",', 1)
                    repair = "removed two stray quotes from the render distance tooltip"
                elif path == "assets/tonsofenchants/lang/en_us.json":
                    fixed = re.sub(r"(?m)^[ \t]*//[^\r\n]*", "", raw)
                    repair = "removed full-line JSON comments"
                elif path == "assets/mowziesmobs/lang/ru_ru.json":
                    fixed = raw.replace(': Умвути Птица Солнца"', ': "Умвути Птица Солнца"')
                    for suffix in ('тся будучи в инвентаре."', 'ния кинжала и дротиков."'):
                        fixed = fixed.replace(suffix + "\r\n", suffix + ",\r\n", 1)
                    repair = "restored missing punctuation in three Russian entries"
                else:
                    raise
                entries = json.loads(fixed)
                repairs.append(f"{label}: {repair}")
            if not isinstance(entries, dict) or any(not isinstance(v, str) for v in entries.values()):
                raise ValueError("expected a JSON object with string values")
        except (ValueError, OSError, BadZipFile, RuntimeError) as error:
            issues.append(f"{label}: {error}")
            return
        target = dictionaries[namespace, locale]
        for key, value in entries.items():
            if key in {"_", "_comment", "comment_id"}:
                continue
            identity = (namespace, locale, key)
            if is_overlay:
                if identity in collisions or (key in target and target[key] != value):
                    overrides.add(identity)
                collisions.discard(identity)
            elif key in target and target[key] != value:
                collisions.add(identity)
            target[key] = value

    if not args.mods.is_dir():
        raise ValueError(f"mods directory does not exist: {args.mods}")
    jars = sorted(args.mods.glob("*.jar"))
    if not jars:
        raise ValueError(f"no JARs in {args.mods}")
    for jar in jars:
        try:
            with ZipFile(jar) as archive:
                scan_archive(archive, jar.name, "", accept, issues)
        except (BadZipFile, OSError) as error:
            issues.append(f"{jar.name}: {error}")

    # Later asset roots have higher priority. Supply them in the client's load order.
    for layer in args.assets:
        if not layer.is_dir():
            raise ValueError(f"asset root does not exist: {layer}")
        for path in sorted(layer.glob("assets/*/lang/*.json")):
            relative = path.relative_to(layer).as_posix()
            if LANG_PATH.fullmatch(relative):
                accept(relative, path.read_bytes, str(path), is_overlay=True)

    if args.jobs.exists() and any(args.jobs.iterdir()):
        raise ValueError("job directory already contains files; use a fresh directory")
    args.jobs.mkdir(parents=True, exist_ok=True)
    job_count = 0
    key_count = 0
    for namespace in sorted({ns for ns, _ in dictionaries}):
        english = dictionaries[namespace, "en_us"]
        translated = dictionaries[namespace, args.locale]
        missing = sorted(english.keys() - translated.keys())
        if args.names_only:
            missing = [
                key for key in missing
                if re.fullmatch(r"(?:item|block)\.[^.]+\.[^.]+", key)
            ]
        rows = []
        size = 0

        def flush():
            nonlocal job_count, key_count, rows, size
            job = {"locale": args.locale, "namespace": namespace, "rows": rows}
            payload = dump(job)
            job_id = sha256(payload.encode()).hexdigest()[:20]
            (args.jobs / f"{namespace}-{job_id}.json").write_text(payload, encoding="utf-8")
            job_count += 1
            key_count += len(rows)
            rows = []
            size = 0

        for key in missing:
            if (namespace, "en_us", key) in collisions:
                continue
            row = [key, english[key]]
            row_size = len(dump(row))
            if rows and (len(rows) >= args.rows or size + row_size > args.chars):
                flush()
            rows.append(row)
            size += row_size
        if rows:
            flush()

    write_json(args.jobs / "_report.json", {
        "jars": len(jars), "jobs": job_count, "keys": key_count,
        "read_errors": issues, "conflicting_values": sorted(collisions),
        "asset_overrides": sorted(overrides), "source_repairs": repairs,
    })
    print(f"{key_count:,} missing keys in {job_count:,} jobs. "
          f"{len(issues)} read errors and {len(collisions)} conflicts. See _report.json.")


def build_pack(args):
    dictionaries = defaultdict(dict)
    missing = 0
    loaded = 0
    jobs = sorted(path for path in args.jobs.glob("*.json") if path.name != "_report.json")
    for path in jobs:
        job = read_json(path)
        namespace, locale, rows = job["namespace"], job["locale"], job["rows"]
        if not isinstance(namespace, str) or not re.fullmatch(r"[a-z0-9_.-]+", namespace):
            raise ValueError(f"{path.name}: invalid namespace")
        if not isinstance(locale, str) or not LOCALE.fullmatch(locale) or locale == "en_us":
            raise ValueError(f"{path.name}: invalid target locale")
        expected_name = f"{namespace}-{sha256(dump(job).encode()).hexdigest()[:20]}.json"
        if path.name != expected_name:
            raise ValueError(f"{path.name}: job content changed")
        result_path = args.results / path.name
        if not result_path.is_file():
            missing += 1
            continue
        result = read_json(result_path)
        if not isinstance(result, dict) or result.keys() != {str(i) for i in range(len(rows))}:
            raise ValueError(f"{path.name}: result must contain exactly the expected row IDs")
        target = dictionaries[namespace, locale]
        for index, (key, source) in enumerate(rows):
            value = result[str(index)]
            if not isinstance(value, str) or (source.strip() and not value.strip()):
                raise ValueError(f"{path.name}: empty or invalid translation for {key}")
            if not source.strip() and value != source:
                raise ValueError(f"{path.name}: whitespace-only source changed for {key}")
            if TOKENS.findall(source) != TOKENS.findall(value):
                raise ValueError(f"{path.name}: formatting differs for {key}")
            if key in target:
                raise ValueError(f"{path.name}: repeated translation for {key}")
            target[key] = value
        loaded += 1

    if not loaded:
        raise ValueError("no completed jobs found")
    if missing and not args.allow_partial:
        raise ValueError(f"{missing} jobs have no result; use --allow-partial for a pilot ZIP")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    # Fixed ZIP metadata keeps identical inputs reproducible.
    with ZipFile(args.output, "w") as archive:
        files = {"pack.mcmeta": {"pack": {
            "pack_format": 15, "description": "Linggango Community Translations",
        }}}
        for (namespace, locale), entries in sorted(dictionaries.items()):
            files[f"assets/{namespace}/lang/{locale}.json"] = dict(sorted(entries.items()))
        for name, value in files.items():
            archive.writestr(ZipInfo(name), dump(value), compress_type=ZIP_DEFLATED)
    print(f"Built {args.output} with {sum(map(len, dictionaries.values())):,} keys "
          f"from {loaded} jobs. {missing} jobs pending.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    scan = commands.add_parser("jobs", help="scan the installed client and generate jobs")
    scan.add_argument("--mods", type=Path, required=True)
    scan.add_argument("--assets", type=Path, action="append", default=[],
                      help="directory containing assets/ (repeat for additional layers)")
    scan.add_argument("--locale", default="ru_ru")
    scan.add_argument("--namespace", action="append", help="restrict to a namespace; repeatable")
    scan.add_argument("--names-only", action="store_true", help="only standard item and block names")
    scan.add_argument("--rows", type=int, default=80)
    scan.add_argument("--chars", type=int, default=8000)
    scan.add_argument("--jobs", type=Path, required=True)
    build = commands.add_parser("build", help="validate completed jobs and write the resource pack")
    build.add_argument("--jobs", type=Path, required=True)
    build.add_argument("--results", type=Path, required=True)
    build.add_argument("--output", type=Path, required=True)
    build.add_argument("--allow-partial", action="store_true")
    args = parser.parse_args()
    if args.command == "jobs":
        if not LOCALE.fullmatch(args.locale) or args.locale == "en_us":
            parser.error("--locale must be a target locale such as ru_ru or es_es")
        if args.rows < 1 or args.chars < 1:
            parser.error("--rows and --chars must be positive")
    try:
        if args.command == "jobs":
            create_jobs(args)
        else:
            build_pack(args)
    except (ValueError, OSError, KeyError, TypeError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
