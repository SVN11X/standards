[Read this page in English](README.en.md)

# prompts

Textos listos para copiar y pegar en cualquier chat de inteligencia artificial (IA).

![Copias un texto de esta carpeta, lo pegas en tu chat de IA y la IA trabaja siguiendo estas reglas.](../docs/images/prompts.es.svg)

## La idea en un minuto

Usas un chat de IA que no conoce este repositorio. Le pides que revise tu código y responde con consejos generales.

Si pegas primero el texto de [review.md](review.md), sabe qué mirar y cómo entregarte el resultado. Un texto así se llama prompt: la instrucción que le das a una IA.

## Qué texto usar

| Si quieres | Copia |
| --- | --- |
| 🏗️ Preparar un proyecto nuevo u ordenar uno que ya existe | [intake.md](intake.md) |
| 📝 Pedir una tarea con todos los datos necesarios | [task.md](task.md) |
| 🔍 Revisar un cambio | [review.md](review.md) |
| ⚙️ Dejar las instrucciones guardadas en tu herramienta | [global-instructions.md](global-instructions.md) |

Los textos están en inglés, pero piden a la IA que te responda en tu idioma. Si usas Claude con el complemento `standards`, no los necesitas: las [skills](../skills/README.md) hacen ese trabajo.

## Un paso más: pegarlos con una tecla

Promptline es un programa de Windows que guarda textos y los pega con una tecla. Esta orden, escrita en la carpeta principal del repositorio, crea un paquete con las peticiones que el estándar entiende:

```bash
python scripts/promptline_pack.py --out standards-pack.json
```

Después impórtalo en Promptline, en Settings, Backup and import.

## Para profundizar

| Si quieres | Lee |
| --- | --- |
| Configurar tu herramienta paso a paso | [SETUP.md](../SETUP.md) |

Las guías enlazadas están en inglés. [Volver al inicio](../README.md)
