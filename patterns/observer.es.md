[Read this page in English](observer.md)

# Observer (observador)

- Estado: use (usar)
- Perfiles: web, software, hardware
- Familia: de comportamiento

## Problema que resuelve

Varias partes del programa deben reaccionar cuando algo cambia. La fuente del cambio no debería necesitar saber quiénes son.

## Úsalo cuando

Un cambio tiene muchos consumidores. Por ejemplo, una UI (interfaz de usuario) que reacciona a los datos, o varios módulos que leen el mismo sensor. Prefiere el sistema de eventos (avisos de que algo pasó) que la plataforma ya te da. Algunos son los eventos del DOM (la estructura de una página web) y EventTarget. Otros son los topics (canales de mensajes) de ROS 2 (Robot Operating System, software para robots). También las señales de una biblioteca de interfaces gráficas.

## No lo uses cuando

Hay exactamente un consumidor. Una llamada directa a una función es más fácil de seguir.

## Señales de que aún no lo necesitas

Solo existe un suscriptor (quien recibe el aviso), o importa el orden de las reacciones.

## Alternativa más simple

Llama a la función directamente. Cuando aparezca un segundo consumidor, usa los eventos propios de la plataforma antes de escribir los tuyos.

## Cómo se ve cuando se usa mal

Cadenas de eventos que nadie puede rastrear. Listeners (funciones que esperan un evento) que nunca se quitan, lo que provoca fugas de memoria. Eventos usados para hacer una pregunta y esperar la respuesta.

## Ejemplo mínimo

```js
const readings = new EventTarget();

export function publishTemperature(celsius) {
  readings.dispatchEvent(new CustomEvent("temperature", { detail: celsius }));
}

readings.addEventListener("temperature", (event) => {
  document.querySelector("#temperature").textContent = `${event.detail} °C`;
});
```

## Referencias

- Original: Gamma, Helm, Johnson, Vlissides. Design Patterns. Addison-Wesley, 1994.
- Gratis: https://refactoring.guru/design-patterns/observer
- Gratis: https://gameprogrammingpatterns.com/observer.html
