# Email Partner Assistant

Pequeño servicio en Python que lee correos entrantes, detecta si el remitente **quiere información** para asociarse o **quiere asociarse** directamente, y responde con el material correspondiente.

## Flujo

1. **Información para asociarse** → envía adjuntos JPG/PDF.
2. **Quiere asociarse** → envía enlace de Jotform.
3. **Quiere desafiliarse** → envía enlace de Jotform de baja.
4. **No relacionado** → no hace nada.

## Requisitos

- Python 3.11+
- Acceso IMAP y SMTP al buzón.

## Configuración

Copia el archivo de ejemplo y ajusta los valores:

```bash
cp config.example.json config.json
```

Variables de entorno requeridas:

- `IMAP_HOST`
- `IMAP_USER`
- `IMAP_PASSWORD`
- `SMTP_HOST`
- `SMTP_PORT`
- `SMTP_USER`
- `SMTP_PASSWORD`

## Ejecución

```bash
python main.py
```

## Notas

- Las palabras clave están en `config.json`.
- Los adjuntos se leen desde las rutas declaradas en `config.json`.
- Puedes automatizarlo con un cron o un scheduler.
