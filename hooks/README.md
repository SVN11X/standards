[Read this page in English](README.en.md)

# hooks

Pequeños programas que se activan solos mientras trabaja la inteligencia artificial (IA), para evitar errores graves.

![Tres momentos: antes de una orden riesgosa pregunta, al guardar un archivo busca contraseñas y cuando te necesita suena un aviso.](../docs/images/hooks.es.svg)

## La idea en un minuto

Pides a la IA que ordene un proyecto y ella decide borrar muchos archivos. Una regla escrita puede olvidarse. Un hook, en cambio, se ejecuta siempre: detiene la orden y te pregunta.

Un hook es un programa que Claude Code ejecuta en un momento fijo, por ejemplo antes de cada orden.

## Qué hacen los principales

| Momento | Archivo | Qué hace |
| --- | --- | --- |
| 🟢 Al empezar | `session_probe.py` | Dice qué modelos de IA hay en el equipo |
| 💬 Con cada petición | `route_prompt.py` | Elige las herramientas que convienen |
| ✋ Antes de una orden | `guard.py` | Pide permiso para borrar, publicar o desplegar |
| 📦 Antes de instalar | `install_gate.py` | Frena extensiones de terceros sin revisar |
| 🔑 Al guardar un archivo | `secret_scan.py` | Detiene a la IA si escribió una contraseña |
| 🔔 Cuando te necesita | `notify.py` | Reproduce un sonido corto |

Los hooks llegan con el complemento `standards` de Claude Code. No hay que activarlos uno por uno.

Tienen límites. Por ejemplo, el control de instalaciones lee las órdenes, así que no ve lo que instala un programa por su cuenta.

## Para profundizar

| Si quieres | Lee |
| --- | --- |
| Ver todos los hooks, cómo apagarlos y sus límites | [Referencia de hooks](../docs/reference/hooks.md) |
| Entender el trabajo sin supervisión | [Autopiloto y hooks](../docs/003-autopilot-and-hooks.md) |

Las guías enlazadas están en inglés. [Volver al inicio](../README.md)
