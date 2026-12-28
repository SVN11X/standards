[Read this page in English](README.en.md)

# agents

Ayudantes de inteligencia artificial (IA) que hacen una parte del trabajo cada uno.

![Una tarea grande se reparte entre varios agentes y cada uno devuelve un resumen.](../docs/images/agents.es.svg)

## La idea en un minuto

Pides a Claude que corrija un error, revise la página web y busque dónde se usa una función. Si lo hace todo en la misma conversación, se llena de detalles y es más fácil perder el hilo.

Un agente es un ayudante que empieza con la mente en blanco, recibe una sola parte y devuelve un resumen. La conversación principal guarda solo el plan.

## Quién hace qué

| Agente | Modelo | Qué hace | ¿Cambia archivos? |
| --- | --- | --- | --- |
| item-worker | Sonnet | Completa una parte del plan de principio a fin | Sí |
| ci-fixer | Sonnet | Corrige una revisión que falló en una propuesta de cambio | Sí |
| repo-scout | Haiku | Responde una pregunta concreta sobre el código | No |
| standard-runner | Haiku | Ejecuta revisiones y pruebas ya decididas | No |
| delegate-runner | Haiku | Entrega una parte sencilla a un modelo local o gratuito | No, lo hace el otro modelo |
| deep-reviewer | Opus | Revisa a fondo un cambio, un repositorio o un plan | No |
| content-auditor | Sonnet | Revisa preguntas, textos e imágenes de estudio | No |
| web-tester | Sonnet | Prueba una página en tamaño de teléfono y de computador | No |
| desktop-tester | Sonnet | Prueba la ventana de un programa de escritorio | No |

El modelo es el tamaño de la IA. Haiku es el más ligero, Sonnet el intermedio y Opus el más capaz.

## Cómo se usan

Claude Code, el programa que ejecuta estos agentes, elige uno según su descripción. Cada archivo de esta carpeta define un agente.

Un agente nuevo necesita una función que ningún otro tenga y una razón. La prueba del estándar comprueba que su nombre, su modelo y sus herramientas sean válidos.

## Para profundizar

| Si quieres | Lee |
| --- | --- |
| Ver cómo se reparte el trabajo | [Varios agentes](../docs/010-multiagent-autopilot.md) |

Las guías enlazadas están en inglés. [Volver al inicio](../README.md)
