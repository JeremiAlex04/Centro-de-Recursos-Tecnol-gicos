# Recuperador de Contactos Móviles (Android / iOS)

Herramienta de terminal en Python (sin dependencias externas) para recuperar contactos desde un móvil conectado a la PC y exportarlos en formato nativo **`.vcf` (vCard 3.0)** —compatible con Android e iOS— además de un respaldo en **`.csv`** para Excel.

## Requisitos
- **Python 3.10+** instalado en Windows.
- **Para Android:** `adb` (Android Platform Tools) instalado (`winget install Google.PlatformTools`) y **Depuración USB** activada en el móvil.
- **Para iOS:** un respaldo local sin cifrar creado con **Dispositivos Apple** o **iTunes** en Windows.

## Uso
Ejecuta doble clic en `Iniciar.bat` o desde terminal:

```powershell
python Herramientas/Celulares/Recuperar-Contactos/main.py
```

1. Conecta el móvil por USB a la PC.
2. Elige el sistema operativo (**Android** o **iOS**).
3. Selecciona **START** para buscar los contactos y guardarlos en `Herramientas/Celulares/Recuperar-Contactos/exports/`.
4. En Android puedes enviar el `.vcf` directamente a `/sdcard/Download/` y usar el modo **Diagnóstico** si el equipo no guarda contactos nuevos.
