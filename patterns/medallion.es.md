[Read this page in English](medallion.md)

# Medallion layers (capas medallón)

- Estado: use (usar)
- Perfiles: data-ai
- Familia: datos

## Problema que resuelve

Un pipeline es una cadena de pasos que procesa datos. A veces mezcla en un solo paso la carga de datos crudos, la limpieza y la lógica del negocio. Por eso no se puede rastrear un error hasta su fuente y volver a procesar es arriesgado.

## Úsalo cuando

Un pipeline se ejecuta muchas veces, con varias fuentes o varios consumidores.

## No lo uses cuando

El trabajo es un análisis de una sola vez o los datos son muy pocos. En ese caso, usa una carpeta de datos crudos y otra de datos procesados.

## Señales de que aún no lo necesitas

Las capas se llaman bronze (bronce), silver (plata) y gold (oro). No lo necesitas si silver es una copia de bronze, o si gold es una copia de silver.

## Alternativa más simple

Dos capas: la cruda, tal como llegó, y la procesada, generada por código.

## Cómo se ve cuando se usa mal

Datos copiados a través de tres capas sin ningún cambio. Reglas del negocio aplicadas en bronze. Tablas gold que leen bronze directamente.

## Ejemplo mínimo

```text
data/
  bronze/sensors/2026-11-07.json   as received, never edited
  silver/readings.parquet          typed, deduplicated, timestamps in UTC
  gold/daily_air_quality.parquet   one row per station and day
```

## Referencias

- Original: Databricks, arquitectura medallón, que la describe como una práctica recomendada, no como un requisito. https://docs.databricks.com/gcp/en/lakehouse/medallion
- Gratis: Cookiecutter Data Science, para la estructura más simple de datos crudos y procesados. https://github.com/drivendataorg/cookiecutter-data-science
