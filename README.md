# Centro de Recursos Tecnológicos

Colección organizada de herramientas, guías y recursos para diagnóstico, mantenimiento y reparación de equipos informáticos y dispositivos móviles.

## Jerarquía del repositorio

```text
Centro-de-Recursos-Tecnol-gicos/
├── catalog/                                # Manifiestos YAML por categoría (fuente de verdad)
│   ├── activacion/                         # kms-tools.yaml, mas.yaml
│   ├── almacenamiento/                     # diskpart-usb.yaml
│   ├── diagnostico/                        # battery-report, bluescreenview, cpu-z-gpu-z, crystaldisk*, hwinfo, occt, etc.
│   ├── drivers/                            # backup-drivers, ddu, driver-booster, sdi-origin, zofti-impresoras
│   ├── moviles/                            # adb-appcontrol, platform-tools, recuperar-contactos, scrcpy
│   ├── recuperacion/                       # bitlocker-recovery, clonezilla, recuva, rescuezilla, robocopy-rescate, testdisk-photorec
│   ├── red/                                # advanced-ip-scanner, reset-red, wifi-claves, wifiinfoview, wlan-report
│   ├── rescate/                            # hirens-bootcd-pe, media-creation-tool, medicat-usb, reparar-arranque, rufus, ventoy, winre-opciones
│   ├── seguridad/                          # adwcleaner, defender-offline, emsisoft-ek, kvrt, malwarebytes, ms-safety-scanner, rkill
│   ├── sistema/                            # chkdsk, gpedit, lockhunter, msiexec-admin, punto-restauracion, reset-*, sfc-dism, sysinternals, winutil
│   ├── software/                           # ninite, revo-uninstaller, sara-office
│   └── virtualizacion/                     # sql-antiguos, vmware-workstation
│
├── Herramientas/                           # Utilidades técnicas y herramientas ejecutables
│   ├── Activacion/
│   │   └── Microsoft-Activation-Script-MAS/
│   ├── Celulares/
│   │   ├── ADB-AppControl/
│   │   └── Recuperar-Contactos/            # CLI Python (Android ADB / iOS respaldos -> .vcf y .csv)
│   ├── Desbloquear/
│   │   └── KMS-Lite-Info/
│   ├── Desinstalacion/
│   │   └── Revo-Uninstaller/
│   ├── Impresoras/
│   │   └── Drivers-Impresoras-Zofti/
│   └── Sistemas/
│       ├── ChrisTitus-Tech-Utility/
│       ├── Driver-Booster/
│       └── Ninite/
│
├── Guia/                                   # Guías paso a paso
│   ├── Almacenamiento/
│   │   └── USB-Doble-Partition/
│   └── Sistema/
│       └── Habilitar-GPEDIT-Local/
│
├── Recursos/                               # Drivers, enlaces y paquetes de virtualización
│   ├── Drivers/
│   ├── SQL/
│   │   └── Versiones-SQL-Server-Antiguas/
│   └── Virtualizacion/
│
├── Scripts/                                # Referencias de scripts de sistema y activación
│   ├── Activacion/
│   │   └── KMS-Tools/
│   └── Windows/
│       └── Group-Policy-Editor/
│
└── PC/                                     # Instaladores, paquetes y notas originales ordenadas
    ├── Desbloquear/
    ├── Instaladores/                       # Driver Booster, Revo Uninstaller
    ├── No ejecuta App.exe/                 # Instrucciones visuales
    └── Notas/                              # Notas .txt originales de referencia
```

## Uso

Explora la carpeta correspondiente al problema o consulta el manifiesto `.yaml` en `catalog/` para ver requisitos, pasos y advertencias de riesgo antes de ejecutar cualquier herramienta.
