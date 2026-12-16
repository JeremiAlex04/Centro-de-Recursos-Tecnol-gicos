"""Módulo Android: búsqueda, extracción de contactos y diagnóstico vía ADB."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from collections import Counter
from pathlib import Path

from exporter import Contact, deduplicate_contacts

MIME_PHONE = "vnd.android.cursor.item/phone_v2"
MIME_EMAIL = "vnd.android.cursor.item/email_v2"
MIME_NAME = "vnd.android.cursor.item/name"
MIME_ORG = "vnd.android.cursor.item/organization"

COMMON_ADB_PATHS = [
    Path(os.environ.get("LOCALAPPDATA", "")) / "Android" / "Sdk" / "platform-tools" / "adb.exe",
    Path("C:/platform-tools/adb.exe"),
    Path("C:/adb/adb.exe"),
]


def find_adb() -> str | None:
    """Busca adb en PATH o en ubicaciones comunes de Windows."""
    in_path = shutil.which("adb")
    if in_path:
        return in_path
    for candidate in COMMON_ADB_PATHS:
        if candidate.is_file():
            return str(candidate)
    return None


def _run_adb(adb: str, args: list[str], serial: str | None = None, timeout: int = 30) -> tuple[int, str, str]:
    cmd = [adb]
    if serial:
        cmd.extend(["-s", serial])
    cmd.extend(args)
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
        return proc.returncode, proc.stdout, proc.stderr
    except subprocess.TimeoutExpired:
        return 124, "", "Tiempo de espera agotado al ejecutar ADB."
    except OSError as exc:
        return 1, "", str(exc)


def list_android_devices(adb: str) -> list[tuple[str, str]]:
    """Devuelve lista de (serial, estado) de dispositivos Android conectados."""
    code, out, _ = _run_adb(adb, ["devices"])
    if code != 0:
        return []
    devices: list[tuple[str, str]] = []
    for line in out.splitlines()[1:]:
        line = line.strip()
        if not line or "\t" not in line:
            continue
        serial, state = line.split("\t", 1)
        devices.append((serial.strip(), state.strip()))
    return devices


def get_device_model(adb: str, serial: str) -> str:
    _, model, _ = _run_adb(adb, ["shell", "getprop", "ro.product.model"], serial)
    _, brand, _ = _run_adb(adb, ["shell", "getprop", "ro.product.brand"], serial)
    _, ver, _ = _run_adb(adb, ["shell", "getprop", "ro.build.version.release"], serial)
    label = f"{brand.strip().title()} {model.strip()}".strip()
    if ver.strip():
        label += f" (Android {ver.strip()})"
    return label or serial


def _parse_content_query(output: str) -> list[dict[str, str]]:
    """Parsea la salida 'Row: N key=val, key2=val2' de `content query`."""
    rows: list[dict[str, str]] = []
    # Cada fila comienza con "Row: <num> "
    row_pattern = re.compile(r"^Row:\s+\d+\s+(.*)$")
    # Claves conocidas separadas por ", <key>="
    key_split = re.compile(r",\s+(?=[a-zA-Z0-9_]+=)")

    for line in output.splitlines():
        m = row_pattern.match(line.strip())
        if not m:
            continue
        body = m.group(1)
        entry: dict[str, str] = {}
        for part in key_split.split(body):
            if "=" not in part:
                continue
            k, v = part.split("=", 1)
            k = k.strip()
            v = v.strip()
            if v == "NULL":
                v = ""
            entry[k] = v
        if entry:
            rows.append(entry)
    return rows


def extract_android_contacts(adb: str, serial: str) -> tuple[list[Contact], dict[str, int]]:
    """
    Extrae todos los contactos accesibles en Android (incluyendo cuentas ocultas).
    Retorna (lista_de_contactos, resumen_por_cuenta).
    """
    # 1. Consultar raw_contacts para mapear cuentas y detectar contactos marcados como eliminados
    _, raw_out, _ = _run_adb(
        adb,
        [
            "shell",
            "content",
            "query",
            "--uri",
            "content://com.android.contacts/raw_contacts",
            "--projection",
            "_id:account_name:account_type:deleted",
        ],
        serial,
        timeout=60,
    )
    raw_rows = _parse_content_query(raw_out)
    raw_account_map: dict[str, str] = {}
    account_counter: Counter[str] = Counter()

    for r in raw_rows:
        rid = r.get("_id", "")
        acc_name = r.get("account_name", "")
        acc_type = r.get("account_type", "")
        deleted = r.get("deleted", "0")
        acc_label = acc_name or acc_type or "Local / Dispositivo"
        if deleted == "1":
            acc_label += " [Eliminado/Pendiente]"
        if rid:
            raw_account_map[rid] = acc_label
        account_counter[acc_label] += 1

    # 2. Consultar tabla data con nombres, teléfonos, correos y organización
    _, data_out, data_err = _run_adb(
        adb,
        [
            "shell",
            "content",
            "query",
            "--uri",
            "content://com.android.contacts/data",
            "--projection",
            "raw_contact_id:display_name:mimetype:data1:data2:data3",
        ],
        serial,
        timeout=90,
    )

    if "No result found" in data_out or (not data_out.strip() and data_err.strip()):
        # Fallback: intentar consulta directa a phones
        _, phone_out, _ = _run_adb(
            adb,
            [
                "shell",
                "content",
                "query",
                "--uri",
                "content://com.android.contacts/data/phones",
                "--projection",
                "raw_contact_id:display_name:data1",
            ],
            serial,
            timeout=60,
        )
        fallback_rows = _parse_content_query(phone_out)
        contacts_map: dict[str, Contact] = {}
        for idx, row in enumerate(fallback_rows):
            rid = row.get("raw_contact_id") or f"f_{idx}"
            c = contacts_map.setdefault(
                rid,
                Contact(
                    display_name=row.get("display_name", ""),
                    account=raw_account_map.get(rid, "Desconocida"),
                    source="Android (ADB)",
                ),
            )
            num = row.get("data1", "")
            if num:
                c.phones.append(num)
        return deduplicate_contacts(list(contacts_map.values())), dict(account_counter)

    data_rows = _parse_content_query(data_out)
    contacts_map = {}

    for row in data_rows:
        rid = row.get("raw_contact_id", "")
        if not rid:
            continue
        c = contacts_map.setdefault(
            rid,
            Contact(
                account=raw_account_map.get(rid, "Local / Dispositivo"),
                source="Android (ADB)",
            ),
        )
        if row.get("display_name") and not c.display_name:
            c.display_name = row["display_name"]

        mime = row.get("mimetype", "")
        d1 = row.get("data1", "")
        d2 = row.get("data2", "")
        d3 = row.get("data3", "")

        if mime == MIME_PHONE and d1:
            c.phones.append(d1)
        elif mime == MIME_EMAIL and d1:
            c.emails.append(d1)
        elif mime == MIME_NAME:
            if d1 and not c.display_name:
                c.display_name = d1
            if d2 and not c.first_name:
                c.first_name = d2
            if d3 and not c.last_name:
                c.last_name = d3
        elif mime == MIME_ORG and d1 and not c.organization:
            c.organization = d1

    return deduplicate_contacts(list(contacts_map.values())), dict(account_counter)


def push_vcf_to_android(adb: str, serial: str, vcf_path: Path) -> tuple[bool, str]:
    """Copia el archivo .vcf a /sdcard/Download/ en el dispositivo Android."""
    remote_path = f"/sdcard/Download/{vcf_path.name}"
    code, out, err = _run_adb(adb, ["push", str(vcf_path), remote_path], serial, timeout=30)
    if code == 0:
        return True, remote_path
    return False, err.strip() or out.strip()


def diagnose_android_contacts(adb: str, serial: str) -> dict[str, str]:
    """
    Diagnostica causas comunes de por qué Android 'no guarda contactos nuevos'
    o 'desaparecen los contactos'.
    """
    report: dict[str, str] = {}

    # 1. Espacio libre en /data
    _, df_out, _ = _run_adb(adb, ["shell", "df", "-h", "/data"], serial)
    df_lines = [ln.strip() for ln in df_out.splitlines() if ln.strip()]
    report["espacio_data"] = df_lines[-1] if len(df_lines) >= 2 else "No disponible"

    # 2. Estado de paquetes clave de contactos
    packages = [
        "com.android.providers.contacts",
        "com.google.android.contacts",
        "com.samsung.android.app.contacts",
    ]
    found_pkgs: list[str] = []
    for pkg in packages:
        _, p_out, _ = _run_adb(adb, ["shell", "pm", "list", "packages", pkg], serial)
        if f"package:{pkg}" in p_out:
            _, dis_out, _ = _run_adb(adb, ["shell", "pm", "list", "packages", "-d", pkg], serial)
            status = "DESHABILITADO" if f"package:{pkg}" in dis_out else "Activo"
            found_pkgs.append(f"{pkg} ({status})")
    report["paquetes_contactos"] = ", ".join(found_pkgs) if found_pkgs else "No detectados"

    # 3. Cuentas configuradas en el dispositivo
    _, acc_out, _ = _run_adb(adb, ["shell", "dumpsys", "account"], serial)
    accounts = re.findall(r"Account \{name=([^,]+), type=([^}]+)\}", acc_out)
    if accounts:
        unique_acc = list(dict.fromkeys(f"{name} ({atype})" for name, atype in accounts))
        report["cuentas"] = "; ".join(unique_acc[:8])
    else:
        report["cuentas"] = "Sin cuentas detectadas (revisar Google/Samsung/Xiaomi)"

    return report


def clear_contacts_cache(adb: str, serial: str) -> tuple[bool, str]:
    """
    Fuerza el cierre de la app de Contactos (NO borra datos del proveedor)
    para destrabar errores de guardado sin perder información.
    """
    targets = ["com.google.android.contacts", "com.samsung.android.app.contacts", "com.android.contacts"]
    stopped: list[str] = []
    for pkg in targets:
        _, p_out, _ = _run_adb(adb, ["shell", "pm", "list", "packages", pkg], serial)
        if f"package:{pkg}" in p_out:
            _run_adb(adb, ["shell", "am", "force-stop", pkg], serial)
            stopped.append(pkg)
    if stopped:
        return True, f"Se reinició la app de contactos: {', '.join(stopped)}"
    return False, "No se encontró una app de contactos estándar para reiniciar."
