[Read this page in English](013-desktop-ux.md)

# 013. UX de escritorio

Una aplicación de escritorio necesita sus propias comprobaciones de UX (experiencia de usuario, es decir, lo fácil y cómodo que es usarla). Una prueba en el navegador no demuestra nada sobre una ventana nativa (una ventana propia del sistema operativo), y las herramientas web de `docs/012-learning-visuals-writing.md` leen páginas. `scripts/desktop_ux.py` mide en una ventana lo que un programa puede comprobar. También prepara y lee una prueba de usabilidad con personas, que es la única prueba de que la aplicación les ayuda. El enrutador (el programa que decide cómo atender cada petición) de `docs/011-request-router.md` añade ambas cosas a las recetas `windows-app` y `learning-app`. También nombra el skill (una guía de pasos que el asistente carga para una tarea) `desktop-improve` y el agente (un asistente de inteligencia artificial que hace tareas) `desktop-tester` para una ventana, un aviso, la bandeja del sistema (los iconos junto al reloj) o un cuadro de diálogo.

## El ciclo

El skill `desktop-improve` trabaja como el dueño pidió el 2026-11-16: hacer la tarea como la hace una persona en el ejecutable real (el programa ya armado, el que se abre), corregir el código y volver a hacer la misma tarea. Primero nombra la tarea con las palabras de la persona. Después mira lo que la ventana deja ver, porque una ventana de tkinter (la biblioteca de Python para hacer ventanas) muestra poco a UI Automation (la función de Windows que permite a un programa leer los controles de una ventana) y una ventana de Win32 o de Go muestra sus controles. Trabaja sobre un perfil de prueba, nunca sobre los datos del dueño. Cada vez que se abre una ventana comprueba el foco (cuál ventana o campo recibe lo que escribes). Una ventana que abre el sistema, como un recordatorio de repaso, no debe quitar el teclado a la aplicación en la que la persona está escribiendo ([Windows window management](https://learn.microsoft.com/windows/win32/uxguide/win-window-mgt)). Una ventana que abre la persona pone el foco en su primer campo.

## Lo que mide un programa

`desktop_ux.py tk MODULE:FACTORY` construye una interfaz de tkinter en su propio proceso (un programa en ejecución). La factory (la función que crea la interfaz) recibe la raíz de Tk (la ventana base) y construye sobre ella, como la clase de la ventana principal de la aplicación. La herramienta abre cada pestaña de cada notebook (el componente de tkinter que agrupa pestañas) en cada tamaño (1024x700 y 800x600 si no se indica otra cosa) y puede guardar una captura de pantalla de cada una. `--scale 1.5` prueba el texto con la escala de Windows al 150 por ciento.

`desktop_ux.py uia --title TEXT` lee el árbol de UI Automation (la lista ordenada de los controles de la ventana) de una ventana en ejecución mediante pywinauto, sea cual sea la tecnología: Win32, WinForms, WPF, Go o Electron. `desktop_ux.py shot --title TEXT --out FILE.png` guarda una imagen de una ventana en ejecución. Ambos funcionan solo en Windows.

En la tabla, las columnas `tk` y `uia` dicen si ese modo comprueba la regla. "Parcial" significa que la comprueba solo en parte. WCAG son las siglas en inglés de las pautas de accesibilidad para el contenido web.

| Regla | tk | uia | Fuente |
| --- | --- | --- | --- |
| Contraste del texto de 4.5:1, o de 3:1 para texto grande | sí | no | [WCAG 2.2, 1.4.3](https://www.w3.org/TR/WCAG22/#contrast-minimum) |
| Zonas pulsables de 24 por 24 px (píxeles), o un círculo de 24 px que no toque ninguna otra zona pulsable | sí | sí | [WCAG 2.2, 2.5.8](https://www.w3.org/TR/WCAG22/#target-size-minimum) |
| Zonas pulsables que se tocan o guardan 5 px de separación | sí | sí | [Windows layout guidelines](https://learn.microsoft.com/windows/win32/uxguide/vis-layout) |
| Texto de 9 puntos o más | sí | no | [Windows font guidelines](https://learn.microsoft.com/windows/win32/uxguide/vis-fonts) |
| Texto cortado por su widget (el elemento de la ventana que lo contiene), y contenido oculto porque la ventana es demasiado pequeña | sí | parcial | [Windows layout guidelines](https://learn.microsoft.com/windows/win32/uxguide/vis-layout) |
| Todo lo que hace un clic también lo hace una tecla | sí | sí | [WCAG 2.2, 2.1.1](https://www.w3.org/TR/WCAG22/#keyboard) |
| Cada control tiene un nombre que dice un lector de pantalla (un programa que lee en voz alta lo que hay en pantalla) | no | sí | [WCAG 2.2, 4.1.2](https://www.w3.org/TR/WCAG22/#name-role-value) |
| Botones con el mismo nombre | no | sí | [WCAG 2.2, 2.4.6](https://www.w3.org/TR/WCAG22/#headings-and-labels) |

Una factory puede devolver un Toplevel (una ventana aparte de tkinter), o un objeto que tenga uno como `.window`. Así también se mide un cuadro de diálogo, un cuestionario o un aviso que la aplicación abre al hacer una acción. Dos reglas más vienen de la primera revisión de una ventana real de cuestionario: una acción que queda debajo de la parte visible de una ventana con desplazamiento, que la persona tiene que desplazar para encontrar, y un párrafo en negrita. Una ventana que nunca estuvo en pantalla es un error, nunca un informe limpio.

`--save RUN.json` guarda una ejecución y `--compare RUN.json` dice qué arregló, qué conservó y qué añadió una ejecución posterior. Los hallazgos se emparejan por regla, control y estado de la ventana. No se emparejan por las rutas de widgets que tkinter numera según el orden de creación, así que un cambio que añade un widget no convierte hallazgos antiguos en nuevos. Con `--strict`, solo un error nuevo hace fallar la ejecución.

Los tamaños dependen del tema (el estilo visual), las fuentes y la pantalla. El informe nombra el tema y los dpi (puntos por pulgada) con los que midió. Por eso una ejecución en Linux es una primera señal y una ejecución en Windows es la evidencia. Ningún programa oye lo que dice un lector de pantalla: haz la tarea principal una vez con Narrator (el lector de pantalla de Windows). [Axe.Windows](https://github.com/microsoft/axe-windows) comprueba muchas más reglas de UI Automation, y su CLI (versión que se usa escribiendo comandos) `AxeWindowsCLI` está en la capacidad (un grupo de herramientas opcionales) `desktop-ux` cuando está instalada.

## Lo que juzga una persona

El agente `desktop-tester` ejecuta las medidas, abre cada captura de pantalla y la juzga según las [ten usability heuristics](https://www.nngroup.com/articles/ten-usability-heuristics/) (diez reglas generales de facilidad de uso). Informa qué hallazgos midió un programa y cuáles juzgó él. No cambia ningún archivo.

[FlaUI-MCP](https://github.com/shanselman/FlaUI-MCP) permite que un agente abra una aplicación de Windows, lea su árbol de UI Automation, haga clic, escriba, envíe teclas y capture una ventana, sin ninguna herramienta de terminal (ventana de comandos), de archivos ni de registro (la base de ajustes de Windows). Es el primer servidor MCP (un programa que da herramientas a un asistente de inteligencia artificial) de la capacidad `desktop-ux`: `python scripts/orchestrate.py mcp config flaui --client claude` imprime su bloque de configuración, con la ruta del ejecutable descargado para que la completes. Maneja lo que tenga el foco del teclado, así que ejecútalo sin nada más abierto. [Windows-MCP](https://github.com/CursorTouch/Windows-MCP) hace lo mismo y mucho más, con acceso completo al sistema y Python 3.14, así que está en pausa.

El [Microsoft Learn MCP server](https://learn.microsoft.com/training/support/mcp) devuelve las guías de UX de Windows en las que se apoya una regla. Dio las reglas anteriores de fuentes, distribución, zonas pulsables y foco. `mcp config microsoft-learn` imprime su bloque, ya que el catálogo ahora incluye servidores remotos a los que se llega por una URL (dirección web). [Accessibility Insights for Windows](https://accessibilityinsights.io/docs/windows/overview/) muestra a una persona el orden de tabulación (el orden en que la tecla Tab recorre los controles) y el árbol de UI Automation cuando Tab se salta un control o queda atrapada en él.

## Lo que solo muestran las personas

`desktop_ux.py protocol --app NAME --task "TEXT" ...` escribe una ficha en `docs/usability/`. Cinco personas del público al que va dirigida hacen las tareas principales de una en una, piensan en voz alta y no reciben ayuda, porque cinco personas encuentran la mayoría de los problemas de usabilidad de un diseño ([Nielsen and Landauer](https://www.nngroup.com/articles/why-you-only-need-to-test-with-5-users/)). La ficha anota si se logró cada tarea, sus segundos, sus errores y dónde dudó la persona. Termina con las diez afirmaciones de la System Usability Scale, o SUS (un cuestionario corto que puntúa la facilidad de uso) (Brooke 2013, SUS: a retrospective, Journal of Usability Studies 8(2), 29 a 40, resumido en [Wikipedia](https://en.wikipedia.org/wiki/System_usability_scale)). El texto en español es una traducción de este estándar, no una versión validada.

`desktop_ux.py evidence` lee las fichas. Da la tasa de éxito y el tiempo mediano (el del medio al ordenarlos) de cada tarea, y la puntuación SUS media frente a 68, el promedio de cientos de estudios (Sauro 2011). Una ronda cuenta cuando la hicieron cinco personas.

## Primera ejecución

El 2026-11-16 sobre un clon (una copia del repositorio) de OpenTutor, en una pantalla virtual de Linux con el tema ttk (los controles con estilo de tkinter) predeterminado a 100 dpi. La herramienta abrió sus seis pestañas en dos tamaños en unos dos segundos y guardó doce capturas de pantalla. Encontró una altura mínima de ventana de 640 px cuando el contenido necesita 663, así que el último ajuste, "Ventana insistente", queda oculto a esa altura sin barra de desplazamiento. También encontró cinco casillas de dominios de 21 px de alto y demasiado juntas, y seis pares de controles separados por 3.8 px. Su primera versión informó que la mayoría de las etiquetas ttk estaban cortadas por 6 px, porque adivinaba el relleno (el espacio interior) del tema. Ahora lee el tamaño que un widget pide con todo su texto. Todavía no se había ejecutado nada en Windows.

El mismo día, sobre la ventana de cuestionario de las capturas de pantalla de Windows del dueño, encontró el botón "Siguiente" 99 px por debajo de la parte visible de la ventana y una pregunta de 688 caracteres en negrita. Su primer intento no informó nada, porque la factory ocultaba la ventana madre del cuestionario. Por eso ahora una ventana que nunca se mostró es un error. Se probó una corrección en una copia local, con un pie fijo para los botones y texto normal para la pregunta. Al compararla con la ejecución guardada el resultado fue 3 fixed, 0 still there, 0 new (3 arreglados, 0 que seguían ahí, 0 nuevos).
