"""Módulo iOS: detección por USB (libimobiledevice) y extracción desde respaldos locales."""

from __future__ import annotations

import os
import plistlib
import shutil
import sqlite3
import subprocess
from dataclasses import dataclass
from pathlib import Path

from exporter import Contact, deduplicate_contacts

# Hash SHA-1 estándar de HomeDomain-Library/AddressBook/AddressBook.sqlitedb en iOS
ADDRESSBOOK_HASH = "31bb7ba8914766d4ba40d6dfb6113c8b614be442"


@dataclass
class IOSBackupInfo:
    path: Path
    device_name: str
    product_version: str
    last_backup: str
    is_encrypted: bool


def detect_ios_usb_devices() -> list[str]:
    """Detecta iPhones/iPads conectados por USB (libimobiledevice o PnP en Windows)."""
    idevice_id = shutil.which("idevice_id")
    if idevice_id:
        try:
            proc = subprocess.run(
                [idevice_id, "-l"],
                capture_output=True,
                text=True,
                timeout=10,
            )
            if proc.returncode == 0:
                found = [ln.strip() for ln in proc.stdout.splitlines() if ln.strip()]
                if found:
                    return found
        except (subprocess.TimeoutExpired, OSError):
            pass

    # Fallback en Windows: detectar dispositivo Apple conectado por USB vía PowerShell PnP
    if os.name == "nt":
        try:
            ps_cmd = (
                "Get-PnpDevice -Status OK | "
                "Where-Object { $_.FriendlyName -match 'Apple iPhone|Apple iPad|Apple Mobile Device' } | "
                "Select-Object -ExpandProperty FriendlyName"
            )
            proc = subprocess.run(
                ["powershell", "-NoProfile", "-Command", ps_cmd],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=8,
            )
            if proc.returncode == 0:
                names = list(dict.fromkeys(ln.strip() for ln in proc.stdout.splitlines() if ln.strip()))
                if names:
                    return names
        except (subprocess.TimeoutExpired, OSError):
            pass

    return []


def find_ios_backups(extra_dir: Path | None = None) -> list[IOSBackupInfo]:
    """Busca respaldos locales de iTunes / Dispositivos Apple en Windows."""
    roots: list[Path] = []
    appdata = os.environ.get("APPDATA")
    userprofile = os.environ.get("USERPROFILE")

    if appdata:
        roots.append(Path(appdata) / "Apple Computer" / "MobileSync" / "Backup")
    if userprofile:
        roots.append(Path(userprofile) / "Apple" / "MobileSync" / "Backup")
    if extra_dir:
        roots.append(extra_dir)

    backups: list[IOSBackupInfo] = []
    seen_paths: set[Path] = set()

    for root in roots:
        if not root.is_dir():
            continue
        for item in root.iterdir():
            if not item.is_dir() or item in seen_paths:
                continue
            manifest_plist = item / "Manifest.plist"
            info_plist = item / "Info.plist"
            if not (manifest_plist.is_file() or info_plist.is_file()):
                continue

            seen_paths.add(item)
            device_name = item.name
            product_version = "Desconocida"
            last_backup = "Desconocida"
            is_encrypted = False

            if info_plist.is_file():
                try:
                    with info_plist.open("rb") as f:
                        info = plistlib.load(f)
                    device_name = str(info.get("Device Name") or info.get("Display Name") or device_name)
                    product_version = str(info.get("Product Version") or product_version)
                    lb = info.get("Last Backup Date")
                    if lb:
                        last_backup = str(lb)
                except Exception:
                    pass

            if manifest_plist.is_file():
                try:
                    with manifest_plist.open("rb") as f:
                        manifest = plistlib.load(f)
                    is_encrypted = bool(manifest.get("IsEncrypted", False))
                except Exception:
                    pass

            backups.append(
                IOSBackupInfo(
                    path=item,
                    device_name=device_name,
                    product_version=product_version,
                    last_backup=last_backup,
                    is_encrypted=is_encrypted,
                )
            )

    return backups


def _locate_addressbook_db(backup_dir: Path) -> Path | None:
    """Ubica AddressBook.sqlitedb dentro de un respaldo iOS (estructura iOS 10+ o antigua)."""
    candidates = [
        backup_dir / ADDRESSBOOK_HASH[:2] / ADDRESSBOOK_HASH,
        backup_dir / ADDRESSBOOK_HASH,
    ]
    for c in candidates:
        if c.is_file():
            return c

    # Intentar buscar en Manifest.db por si el nombre relativo varía
    manifest_db = backup_dir / "Manifest.db"
    if manifest_db.is_file():
        try:
            conn = sqlite3.connect(f"file:{manifest_db}?mode=ro", uri=True)
            cur = conn.cursor()
            cur.execute(
                "SELECT fileID FROM Files WHERE relativePath LIKE '%AddressBook.sqlitedb' LIMIT 1"
            )
            row = cur.fetchone()
            conn.close()
            if row and row[0]:
                fid = str(row[0])
                p = backup_dir / fid[:2] / fid
                if p.is_file():
                    return p
        except sqlite3.Error:
            pass

    return None


def extract_ios_contacts(backup_dir: Path) -> list[Contact]:
    """Extrae contactos desde AddressBook.sqlitedb de un respaldo iOS sin cifrar."""
    db_path = _locate_addressbook_db(backup_dir)
    if not db_path:
        raise FileNotFoundError(
            "No se encontró la base de datos de contactos (AddressBook.sqlitedb) en el respaldo."
        )

    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    cur = conn.cursor()

    try:
        cur.execute(
            """
            SELECT ROWID, First, Last, Organization
            FROM ABPerson
            """
        )
        persons = cur.fetchall()
    except sqlite3.DatabaseError as exc:
        conn.close()
        raise RuntimeError(
            "No se pudo leer la base de datos SQLite (es probable que el respaldo esté cifrado)."
        ) from exc

    contacts_map: dict[int, Contact] = {}
    for rowid, first, last, org in persons:
        contacts_map[rowid] = Contact(
            first_name=str(first or "").strip(),
            last_name=str(last or "").strip(),
            organization=str(org or "").strip(),
            account="iOS Backup",
            source="iOS (Respaldo local)",
        )

    # ABMultiValue: property 3 = teléfono, property 4 = correo electrónico
    try:
        cur.execute(
            """
            SELECT record_id, property, value
            FROM ABMultiValue
            WHERE property IN (3, 4) AND value IS NOT NULL
            """
        )
        for record_id, prop, value in cur.fetchall():
            if record_id not in contacts_map:
                continue
            val = str(value).strip()
            if not val:
                continue
            if prop == 3:
                contacts_map[record_id].phones.append(val)
            elif prop == 4:
                contacts_map[record_id].emails.append(val)
    except sqlite3.Error:
        pass
    finally:
        conn.close()

    return deduplicate_contacts(list(contacts_map.values()))
