[Read this page in English](facade.md)

# Facade (fachada)

- Estado: use (usar)
- Perfiles: web, software
- Familia: estructural

## Problema que resuelve

El código que usa un subsistema tiene que coordinar varios pasos y repite esa lógica en muchos lugares. Un ejemplo es una API (la puerta por la que un programa habla con otro) con autenticación, reintentos y conversión de unidades.

## Úsalo cuando

La misma secuencia de varios pasos contra un subsistema aparece en más de un lugar.

## No lo uses cuando

Solo envolvería una llamada, u ocultaría algo que quien llama necesita de verdad.

## Señales de que aún no lo necesitas

Solo un lugar del código habla con el subsistema.

## Alternativa más simple

Un módulo (un archivo de código) con unas pocas funciones bien nombradas. Eso ya es una fachada.

## Cómo se ve cuando se usa mal

Una fachada que crece hasta mostrarlo todo. Una fachada que todavía deja pasar los tipos de datos del subsistema a quien la llama.

## Ejemplo mínimo

```js
const API = "https://api.example.com";

export async function getForecast(city) {
  const response = await fetch(`${API}/forecast?city=${encodeURIComponent(city)}`);
  if (!response.ok) throw new Error(`Forecast request failed with status ${response.status}`);
  const data = await response.json();
  return { city, celsius: data.temperature.value };
}
```

## Referencias

- Original: Gamma, Helm, Johnson, Vlissides. Design Patterns. Addison-Wesley, 1994.
- Gratis: https://refactoring.guru/design-patterns/facade
