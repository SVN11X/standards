[Read this page in English](008-local-control-patch.md)

# Controles locales de benchmarks y decisiones pendientes

Este parche (un conjunto de cambios que se agrega a lo que ya existe) amplía Standards AI Control sin reemplazar el analizador, el ejecutor (la parte que hace el trabajo), el registro de modelos ni el control de privacidad. **No** desbloquea las 11 decisiones heredadas y no convierte el dashboard (el panel de control que ves en el navegador) en una consola de comandos sin restricciones.

## Funciones seguras

- Vista **Operations** (operaciones) del dashboard: revisa 11 bloqueos documentados, agrupados en técnicos, humanos, de credenciales (claves y contraseñas) o de revisión. La clasificación es solo orientativa. Cambiar un bloqueo a "done" (hecho) todavía exige evidencia y mantener el plan al día.
- Vista previa de tres benches (pruebas que miden cómo rinde un modelo de inteligencia artificial, o IA) nuevos mediante el `scripts/analyze.py plan` existente.
- Inicio explícito de un lote de benchmarks solo local mediante el analizador existente (`refactor-module`, `review-diff`, `decompose`). El modelo está restringido a `qwen3.5-9b-ctx16k`. Las ejecuciones se limitan a 2 horas y 3 repeticiones por tarea.
- Cancelación del trabajo **que inició este proceso del dashboard** (un proceso es un programa en ejecución), no de procesos cualesquiera.
- Vista de la salida del comando capturada, la tarea, el modelo, el estado y el código de salida (el número con el que un programa dice si terminó bien).

El servidor de control sigue escuchando solo en 127.0.0.1 (la dirección de tu propio equipo). Los endpoints (direcciones del servidor que reciben peticiones) que cambian algo exigen varias cosas: un token (una clave) impredecible por sesión, un origen del navegador que coincida, un Host (la dirección a la que va la petición) local, el tipo de contenido JSON (un formato de datos) y un clic o confirmación explícitos. Solo se aceptan los comandos de una lista permitida. No hay shell (un intérprete que ejecuta cualquier comando). Ejecutar un bench local nunca instala modelos, usa inferencia remota (usar un modelo que funciona en otra máquina), toca claves ni cambia aprobaciones.

## Uso en Windows

```powershell
cd C:\my_drive\Portafolio\standards
python -m unittest discover -s tests -p "test_control_jobs.py"
python -m unittest discover -s tests -p "test_next_actions.py"
python scripts\verify.py --level standard
python scripts\control.py serve --repo .
```

Abre `http://127.0.0.1:8765` y selecciona **Operations**. La primera operación es **Plan only** (solo plan), que no ejecuta benchmarks. Ejecuta benchmarks solo después de comprobar que la GPU (tarjeta gráfica) está libre y que el tiempo estimado es aceptable. Los benchmarks anteriores conservan su historial y su lógica para continuar donde quedaron. Este parche nunca llama a `--restart`.

## Límites explícitos

- Los valores de tokens (fragmentos de texto en que un modelo mide la longitud) y de rendimiento todavía dependen de la telemetría (los datos de medición) real de cada motor.
- Otros proveedores MCP (servidores que le ofrecen herramientas a la IA), la publicación, las claves de la nube, la validación de visión y las decisiones de consentimiento **no** quedan aprobados automáticamente por este parche.
- La acción de cancelar pide que termine su proceso hijo directo. En Windows, los descendientes del subproceso (los programas que este haya iniciado) pueden continuar. Usa la limpieza del árbol de procesos del ejecutor existente si algún proceso sobrevive.
- La ejecución de planes de trabajo sigue bajo el control de `execute.py` y de las aprobaciones de Git existentes. Este parche no hace merge (unir cambios a la rama principal) ni push (subir cambios) de forma automática, y tampoco borra ramas (líneas de trabajo aparte) ni worktrees (copias de trabajo aparte).
- La verificación real de hardware e integración se debe ejecutar en la computadora Windows del dueño. Las pruebas unitarias (pruebas de partes pequeñas del código) sin conexión cubren el nuevo comportamiento de control seguro.
