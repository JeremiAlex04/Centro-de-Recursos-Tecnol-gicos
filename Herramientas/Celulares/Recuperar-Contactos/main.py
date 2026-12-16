"""Recuperador de Contactos Móviles (Terminal) — Android (ADB) e iOS (Respaldos)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from android_handler import (
    clear_contacts_cache,
    diagnose_android_contacts,
    extract_android_contacts,
    find_adb,
    get_device_model,
    list_android_devices,
    push_vcf_to_android,
)
from exporter import build_output_paths, copy_exports_to_downloads, export_csv, export_vcard
from ios_handler import detect_ios_usb_devices, extract_ios_contacts, find_ios_backups

BASE_DIR = Path(__file__).resolve().parent


def _clear_screen() -> None:
    os.system("cls" if os.name == "nt" else "clear")


def _header(subtitle: str = "") -> None:
    print("=" * 64)
    print("  RECUPERADOR DE CONTACTOS MOVILES (Android / iOS)")
    if subtitle:
        print(f"  {subtitle}")
    print("=" * 64)


def _pause() -> None:
    input("\nPresiona ENTER para continuar...")


def _select_android_device(adb: str) -> str | None:
    devices = list_android_devices(adb)
    if not devices:
        print("\n[!] No se detectó ningún dispositivo Android conectado.")
        print("    Verifica lo siguiente:")
        print("    1. Cable USB conectado (que transfiera datos, no solo carga).")
        print("    2. Opciones de desarrollador -> Depuración USB activada.")
        print("    3. Aceptar el mensaje '¿Permitir depuración USB?' en el teléfono.")
        return None

    ready: list[str] = []
    print("\nDispositivos detectados:")
    for serial, state in devices:
        if state == "device":
            model = get_device_model(adb, serial)
            ready.append(serial)
            print(f"  [{len(ready)}] {model} ({serial}) - Listo")
        elif state == "unauthorized":
            print(f"  [!] {serial} - NO AUTORIZADO (acepta el aviso en la pantalla del móvil)")
        else:
            print(f"  [!] {serial} - Estado: {state}")

    if not ready:
        return None
    if len(ready) == 1:
        return ready[0]

    while True:
        choice = input(f"\nElige dispositivo [1-{len(ready)}]: ").strip()
        if choice.isdigit() and 1 <= int(choice) <= len(ready):
            return ready[int(choice) - 1]
        print("Opción inválida.")


def flow_android() -> None:
    adb = find_adb()
    if not adb:
        _clear_screen()
        _header("Modo Android (USB / ADB)")
        print("\n[!] No se encontró 'adb' (Android Platform Tools) en esta PC.")
        print("    Instálalo con:  winget install Google.PlatformTools")
        print("    O coloca adb.exe en C:\\platform-tools\\ y vuelve a intentar.")
        _pause()
        return

    while True:
        _clear_screen()
        _header("Modo Android (USB / ADB)")
        print(f"\nADB detectado: {adb}")
        print("[*] Detectando dispositivo Android conectado por USB...")

        serial = _select_android_device(adb)
        if not serial:
            print("\nOpciones:")
            print("  [R] Reintentar detección de dispositivo")
            print("  [0] Volver al menú principal")
            retry = input("\nElige una opción: ").strip().lower()
            if retry == "0":
                return
            continue

        model = get_device_model(adb, serial)
        print(f"\n[OK] Dispositivo listo: {model} ({serial})")
        print("\nOpciones:")
        print("  [1] START — Iniciar búsqueda de contactos y guardar (.vcf + .csv)")
        print("  [2] Diagnóstico — Revisar por qué no guarda contactos nuevos")
        print("  [R] Volver a detectar dispositivo")
        print("  [0] Volver al menú principal")

        op = input("\nElige una opción: ").strip().lower()
        if op == "0":
            return
        if op == "r":
            continue

        if op == "1":
            print("\n[*] Buscando contactos en el dispositivo (incluyendo cuentas ocultas)...")
            contacts, accounts = extract_android_contacts(adb, serial)

            if accounts:
                print("\nResumen por cuenta encontrada en el teléfono:")
                for acc, count in sorted(accounts.items(), key=lambda x: -x[1]):
                    print(f"  - {acc}: {count} registros")

            if not contacts:
                print("\n[!] No se encontraron contactos accesibles vía ADB.")
                print("    Sugerencia: revisa si los contactos estaban en Google Contacts")
                print("    (https://contacts.google.com) o si falta activar la cuenta.")
                _pause()
                continue

            vcf_path, csv_path = build_output_paths(BASE_DIR, "android")
            export_vcard(contacts, vcf_path)
            export_csv(contacts, csv_path)
            dl_vcf, dl_csv = copy_exports_to_downloads(vcf_path, csv_path)

            print(f"\n[OK] Se recuperaron {len(contacts)} contactos.")
            print(f"  - Guardado en herramienta (.vcf): {vcf_path}")
            print(f"  - Guardado en herramienta (.csv): {csv_path}")
            print(f"  - Guardado en Descargas   (.vcf): {dl_vcf}")
            print(f"  - Guardado en Descargas   (.csv): {dl_csv}")

            send = input("\n¿Enviar el archivo .vcf a /sdcard/Download/ del celular ahora? (s/n): ").strip().lower()
            if send == "s":
                ok, msg = push_vcf_to_android(adb, serial, vcf_path)
                if ok:
                    print(f"[OK] Archivo copiado al celular en: {msg}")
                    print("     Abre 'Archivos' -> 'Descargas' en el móvil y toca el .vcf para importarlos.")
                else:
                    print(f"[!] No se pudo copiar al celular: {msg}")
            _pause()

        elif op == "2":
            print("\n[*] Ejecutando diagnóstico de contactos en Android...")
            rep = diagnose_android_contacts(adb, serial)
            print(f"\n  Espacio en /data       : {rep.get('espacio_data')}")
            print(f"  Apps de Contactos      : {rep.get('paquetes_contactos')}")
            print(f"  Cuentas configuradas   : {rep.get('cuentas')}")
            print("\nCausas frecuentes si 'no guarda contactos nuevos':")
            print("  1. Almacenamiento interno lleno (dejar al menos 1-2 GB libres).")
            print("  2. Filtro de visualización activo en Contactos (activar 'Todos los contactos').")
            print("  3. App 'Almacenamiento de contactos' deshabilitada o con caché trabada.")

            fix = input("\n¿Deseas reiniciar la app de Contactos (seguro, no borra datos)? (s/n): ").strip().lower()
            if fix == "s":
                ok, msg = clear_contacts_cache(adb, serial)
                print(f"[{'OK' if ok else '!'}] {msg}")
            _pause()


def flow_ios() -> None:
    while True:
        _clear_screen()
        _header("Modo iOS (iPhone / iPad)")
        print("\n[*] Detectando dispositivo iOS conectado por USB...")

        usb_devices = detect_ios_usb_devices()
        backups = find_ios_backups()

        if usb_devices:
            print(f"[OK] Dispositivo iOS detectado por USB: {', '.join(usb_devices)}")
        else:
            print("[!] No se detectó un iPhone/iPad conectado por USB.")
            print("    Conéctalo y confía en esta PC ('Confiar en esta computadora').")

        if backups:
            print(f"[OK] Respaldos locales disponibles en esta PC: {len(backups)}")
        else:
            print("[*] Sin respaldos locales aún (iTunes / Dispositivos Apple).")

        if not usb_devices and not backups:
            print("\nOpciones:")
            print("  [R] Reintentar detección de dispositivo")
            print("  [2] Indicar manualmente una carpeta de respaldo iOS")
            print("  [0] Volver al menú principal")
            op = input("\nElige una opción: ").strip().lower()
            if op == "0":
                return
            if op != "2":
                continue
        else:
            print("\nOpciones:")
            print("  [1] START — Iniciar búsqueda de contactos en respaldos locales (.vcf + .csv)")
            print("  [2] Indicar manualmente una carpeta de respaldo iOS")
            print("  [R] Volver a detectar dispositivo")
            print("  [0] Volver al menú principal")
            op = input("\nElige una opción: ").strip().lower()
            if op == "0":
                return
            if op == "r":
                continue

        extra_dir: Path | None = None
        if op == "2":
            raw_path = input("Ruta de la carpeta que contiene el respaldo iOS: ").strip().strip('"')
            if raw_path:
                extra_dir = Path(raw_path)
            backups = find_ios_backups(extra_dir)

        if not backups:
            print("\n[!] No se encontraron respaldos locales de iOS en esta PC.")
            print("    Pasos rápidos:")
            print("    1. Conecta el iPhone y abre 'Dispositivos Apple' o 'iTunes'.")
            print("    2. Crea un respaldo local en esta PC (sin marcar 'Cifrar respaldo local').")
            print("    3. Vuelve a ejecutar START aquí.")
            _pause()
            continue

        print("\nRespaldos encontrados:")
        for idx, b in enumerate(backups, start=1):
            enc = "CIFRADO (no legible)" if b.is_encrypted else "Sin cifrar (Listo)"
            print(f"  [{idx}] {b.device_name} | iOS {b.product_version} | {b.last_backup} | {enc}")

        sel = input(f"\nElige respaldo [1-{len(backups)}]: ").strip()
        if not sel.isdigit() or not (1 <= int(sel) <= len(backups)):
            print("Opción inválida.")
            _pause()
            continue

        chosen = backups[int(sel) - 1]
        if chosen.is_encrypted:
            print("\n[!] Este respaldo está cifrado. Desactiva 'Cifrar respaldo local' en iTunes/Dispositivos Apple")
            print("    y realiza un nuevo respaldo para poder extraer AddressBook.sqlitedb.")
            _pause()
            continue

        print(f"\n[*] Buscando contactos en respaldo de '{chosen.device_name}'...")
        try:
            contacts = extract_ios_contacts(chosen.path)
        except Exception as exc:
            print(f"\n[!] Error al leer respaldo iOS: {exc}")
            _pause()
            continue

        if not contacts:
            print("\n[!] No se encontraron contactos en la base de datos del respaldo.")
            _pause()
            continue

        vcf_path, csv_path = build_output_paths(BASE_DIR, "ios")
        export_vcard(contacts, vcf_path)
        export_csv(contacts, csv_path)
        dl_vcf, dl_csv = copy_exports_to_downloads(vcf_path, csv_path)

        print(f"\n[OK] Se recuperaron {len(contacts)} contactos.")
        print(f"  - Guardado en herramienta (.vcf): {vcf_path}")
        print(f"  - Guardado en herramienta (.csv): {csv_path}")
        print(f"  - Guardado en Descargas   (.vcf): {dl_vcf}")
        print(f"  - Guardado en Descargas   (.csv): {dl_csv}")
        print("\nCómo importarlo en iPhone:")
        print("  - Sube el archivo .vcf a iCloud.com -> Contactos -> Importar vCard,")
        print("    o envíatelo por correo/AirDrop y ábrelo en el iPhone.")
        _pause()


def main() -> None:
    while True:
        _clear_screen()
        _header("Conecta el móvil por USB y elige el sistema operativo")
        print("\n  [1] Android (vía ADB)")
        print("  [2] iOS / iPhone (vía respaldo local)")
        print("  [0] Salir")

        choice = input("\nSelecciona el sistema operativo del móvil: ").strip()
        if choice == "1":
            flow_android()
        elif choice == "2":
            flow_ios()
        elif choice == "0":
            print("\nHasta luego.")
            sys.exit(0)
        else:
            print("\nOpción no válida.")
            _pause()


if __name__ == "__main__":
    main()
