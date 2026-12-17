#!/usr/bin/env python3
"""Validate pgs-addons-market registry.json, .pgsaddon archives, and preview assets."""

from __future__ import annotations

import hashlib
import json
import pathlib
import re
import sys
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
REGISTRY_PATH = ROOT / "registry.json"
MAX_ENTRIES = 256
MAX_FILE_BYTES = 32 * 1024 * 1024
MAX_TOTAL_BYTES = 128 * 1024 * 1024
RESERVED_IDS = {"bps_dda", "corporate_annual", "academic_monograph"}
FORBIDDEN_SECRET_KEYS = {"api_key", "apikey", "token", "access_token", "secret", "password", "authorization"}
MARKET_PREFIXES = (
    "https://diorz38.github.io/pgs-addons-market/",
    "https://raw.githubusercontent.com/storytold/pgs-addons-market/main/",
    "https://raw.githubusercontent.com/diorz38/pgs-addons-market/main/",
)


def check_secrets(value: object, loc: str, errors: list[str]) -> None:
    if isinstance(value, dict):
        for k, v in value.items():
            if isinstance(k, str) and k.lower() in FORBIDDEN_SECRET_KEYS:
                errors.append(f"{loc}: forbidden secret field '{k}'")
            check_secrets(v, loc, errors)
    elif isinstance(value, list):
        for item in value:
            check_secrets(item, loc, errors)


def check_local_asset_url(url: str, label: str, errors: list[str]) -> None:
    for prefix in MARKET_PREFIXES:
        if url.startswith(prefix):
            rel = url[len(prefix) :].lstrip("/")
            if not (ROOT / rel).is_file():
                errors.append(f"{label}: referenced asset does not exist in repo: {rel}")
            return


def validate_archive(addon_id: str, zip_path: pathlib.Path, entry: dict, errors: list[str]) -> None:
    data = zip_path.read_bytes()
    actual_sha = hashlib.sha256(data).hexdigest()
    actual_size = len(data)
    if entry.get("sha256") != actual_sha:
        errors.append(f"{addon_id}: sha256 mismatch (registry={entry.get('sha256')}, actual={actual_sha})")
    if entry.get("size_bytes") != actual_size:
        errors.append(f"{addon_id}: size_bytes mismatch (registry={entry.get('size_bytes')}, actual={actual_size})")

    with zipfile.ZipFile(zip_path, "r") as zf:
        infos = zf.infolist()
        if len(infos) > MAX_ENTRIES:
            errors.append(f"{addon_id}: archive has {len(infos)} entries (> {MAX_ENTRIES})")
        total = 0
        names: set[str] = set()
        for info in infos:
            name = info.filename
            if name.startswith("/") or ".." in pathlib.PurePosixPath(name).parts or ":" in name:
                errors.append(f"{addon_id}: unsafe archive entry path '{name}'")
            if info.file_size > MAX_FILE_BYTES:
                errors.append(f"{addon_id}: entry '{name}' exceeds {MAX_FILE_BYTES} bytes")
            total += info.file_size
            names.add(name)
        if total > MAX_TOTAL_BYTES:
            errors.append(f"{addon_id}: total uncompressed size {total} exceeds {MAX_TOTAL_BYTES}")

        if "addon.json" not in names:
            errors.append(f"{addon_id}: missing addon.json")
            return
        manifest = json.loads(zf.read("addon.json").decode("utf-8"))
        if manifest.get("schema_version") != 1:
            errors.append(f"{addon_id}: unsupported addon.json schema_version {manifest.get('schema_version')}")
        if manifest.get("id") != addon_id:
            errors.append(f"{addon_id}: manifest id '{manifest.get('id')}' does not match registry id")
        if not str(manifest.get("note", "")).strip():
            errors.append(f"{addon_id}: addon.json note must not be empty")

        provides = [str(p).lower() for p in entry.get("provides", [])]
        if "publication" in provides:
            prof_rel = manifest.get("profile") or "profile.json"
            if prof_rel not in names:
                errors.append(f"{addon_id}: Publication add-on missing profile '{prof_rel}'")
            else:
                prof = json.loads(zf.read(prof_rel).decode("utf-8"))
                routing = prof.get("sheet_routing", {})
                for field in ("cover_patterns", "divider_patterns", "narrative_patterns", "table_patterns", "chart_patterns", "graphic_patterns"):
                    for pat in routing.get(field, []):
                        try:
                            re.compile(pat)
                        except re.error as exc:
                            errors.append(f"{addon_id}: invalid regex in {field} '{pat}': {exc}")

        ai_rel = manifest.get("ai_providers")
        if ai_rel and ai_rel in names:
            check_secrets(json.loads(zf.read(ai_rel).decode("utf-8")), f"{addon_id}/{ai_rel}", errors)


def main() -> int:
    errors: list[str] = []
    registry = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    addons = registry.get("addons", [])
    seen_ids: set[str] = set()

    for entry in addons:
        addon_id = str(entry.get("id", "")).strip()
        if not addon_id or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{1,62}", addon_id):
            errors.append(f"invalid addon id '{addon_id}'")
            continue
        if addon_id in RESERVED_IDS:
            errors.append(f"reserved addon id '{addon_id}'")
        if addon_id in seen_ids:
            errors.append(f"duplicate addon id '{addon_id}'")
        seen_ids.add(addon_id)
        if not str(entry.get("note", "")).strip():
            errors.append(f"{addon_id}: registry entry note must not be empty")

        dl_url = str(entry.get("download_url", ""))
        check_local_asset_url(dl_url, f"{addon_id}.download_url", errors)
        if entry.get("thumbnail_url"):
            check_local_asset_url(str(entry["thumbnail_url"]), f"{addon_id}.thumbnail_url", errors)
        for purl in entry.get("preview_urls", []):
            check_local_asset_url(str(purl), f"{addon_id}.preview_urls", errors)

        zip_path = ROOT / "addons" / f"{addon_id}.pgsaddon"
        if not zip_path.is_file():
            errors.append(f"{addon_id}: missing archive {zip_path.relative_to(ROOT)}")
        else:
            validate_archive(addon_id, zip_path, entry, errors)

    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1
    print(f"OK: validated {len(addons)} market add-on(s) in registry.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
