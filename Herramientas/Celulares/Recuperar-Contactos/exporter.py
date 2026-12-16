"""Exportador de contactos a formatos nativos (.vcf vCard 3.0 y .csv)."""

from __future__ import annotations

import csv
import shutil
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path


@dataclass
class Contact:
    """Representa un contacto recuperado desde Android o iOS."""

    display_name: str = ""
    first_name: str = ""
    last_name: str = ""
    phones: list[str] = field(default_factory=list)
    emails: list[str] = field(default_factory=list)
    organization: str = ""
    account: str = ""
    source: str = ""

    def resolved_name(self) -> str:
        if self.display_name.strip():
            return self.display_name.strip()
        full = f"{self.first_name.strip()} {self.last_name.strip()}".strip()
        if full:
            return full
        if self.phones:
            return self.phones[0]
        if self.emails:
            return self.emails[0]
        return "Sin nombre"

    def is_valid(self) -> bool:
        return bool(
            self.display_name.strip()
            or self.first_name.strip()
            or self.last_name.strip()
            or self.phones
            or self.emails
        )


def _escape_vcard(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace("\n", "\\n")
        .replace("\r", "")
        .replace(";", "\\;")
        .replace(",", "\\,")
    )


def deduplicate_contacts(contacts: list[Contact]) -> list[Contact]:
    """Elimina duplicados exactos y normaliza listas de teléfonos/correos."""
    seen: set[tuple[str, tuple[str, ...], tuple[str, ...]]] = set()
    result: list[Contact] = []

    for c in contacts:
        if not c.is_valid():
            continue
        clean_phones = list(dict.fromkeys(p.strip() for p in c.phones if p.strip()))
        clean_emails = list(dict.fromkeys(e.strip() for e in c.emails if e.strip()))
        c.phones = clean_phones
        c.emails = clean_emails

        key = (
            c.resolved_name().lower(),
            tuple(p.replace(" ", "").replace("-", "") for p in clean_phones),
            tuple(e.lower() for e in clean_emails),
        )
        if key not in seen:
            seen.add(key)
            result.append(c)

    return result


def export_vcard(contacts: list[Contact], output_path: Path) -> Path:
    """Exporta contactos a vCard 3.0 (.vcf), compatible con Android e iOS."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []

    for c in contacts:
        fn = _escape_vcard(c.resolved_name())
        last = _escape_vcard(c.last_name.strip())
        first = _escape_vcard(c.first_name.strip())
        if not first and not last:
            parts = c.resolved_name().split(" ", 1)
            first = _escape_vcard(parts[0])
            last = _escape_vcard(parts[1]) if len(parts) > 1 else ""

        lines.append("BEGIN:VCARD")
        lines.append("VERSION:3.0")
        lines.append(f"N;CHARSET=UTF-8:{last};{first};;;")
        lines.append(f"FN;CHARSET=UTF-8:{fn}")

        if c.organization.strip():
            lines.append(f"ORG;CHARSET=UTF-8:{_escape_vcard(c.organization.strip())}")

        for phone in c.phones:
            lines.append(f"TEL;TYPE=CELL:{phone}")

        for email in c.emails:
            lines.append(f"EMAIL;TYPE=INTERNET:{email}")

        if c.account.strip():
            lines.append(
                f"NOTE;CHARSET=UTF-8:Cuenta origen: {_escape_vcard(c.account.strip())}"
            )

        lines.append("END:VCARD")

    # vCard recomienda CRLF (\r\n) para máxima compatibilidad en Android e iOS
    output_path.write_text("\r\n".join(lines) + "\r\n", encoding="utf-8")
    return output_path


def export_csv(contacts: list[Contact], output_path: Path) -> Path:
    """Exporta contactos a CSV con BOM UTF-8 (abre con tildes correctas en Excel)."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            ["Nombre", "Teléfonos", "Correos", "Organización", "Cuenta", "Origen"]
        )
        for c in contacts:
            writer.writerow(
                [
                    c.resolved_name(),
                    " | ".join(c.phones),
                    " | ".join(c.emails),
                    c.organization,
                    c.account,
                    c.source,
                ]
            )
    return output_path


def build_output_paths(base_dir: Path, os_label: str) -> tuple[Path, Path]:
    """Genera rutas con timestamp para .vcf y .csv dentro de la carpeta exports/."""
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    exports_dir = base_dir / "exports"
    vcf_path = exports_dir / f"contactos_{os_label}_{stamp}.vcf"
    csv_path = exports_dir / f"contactos_{os_label}_{stamp}.csv"
    return vcf_path, csv_path


def get_pc_downloads_dir() -> Path:
    """Obtiene la carpeta Downloads / Descargas del usuario en la PC."""
    home = Path.home()
    for candidate in (home / "Downloads", home / "Descargas"):
        if candidate.is_dir():
            return candidate
    fallback = home / "Downloads"
    fallback.mkdir(parents=True, exist_ok=True)
    return fallback


def copy_exports_to_downloads(vcf_path: Path, csv_path: Path) -> tuple[Path, Path]:
    """Copia los archivos .vcf y .csv también a la carpeta Descargas/Downloads de la PC."""
    downloads_dir = get_pc_downloads_dir()
    dl_vcf = downloads_dir / vcf_path.name
    dl_csv = downloads_dir / csv_path.name
    shutil.copy2(vcf_path, dl_vcf)
    shutil.copy2(csv_path, dl_csv)
    return dl_vcf, dl_csv
