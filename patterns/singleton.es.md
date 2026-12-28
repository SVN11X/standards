[Read this page in English](singleton.md)

# Singleton (instancia única)

- Estado: avoid unless justified (evitar salvo que se justifique)
- Perfiles: software
- Familia: de creación

## Problema que resuelve

Promete que una clase (un molde para crear objetos) tendrá exactamente una instancia (un objeto creado con ese molde), accesible desde todo el programa.

## Úsalo cuando

Casi nunca. El caso válido y poco común es un recurso que existe físicamente una sola vez. Su API (la puerta por la que se usa desde el código) debe obligar a respetarlo. Un ejemplo es un periférico de hardware. Aun así, créalo una vez y pásalo a quien lo use.

## No lo uses cuando

Se trata de configuración, loggers (objetos que registran mensajes), conexiones a bases de datos o cachés (copias guardadas para ir más rápido). Estos son los casos comunes, y en todos es mejor pasarlos como parámetros (datos que recibe una función).

## Señales de que aún no lo necesitas

Lo quieres porque pasar el objeto de un lado a otro te parece tedioso. Eso es una señal sobre el diseño, no una razón para usar estado global (datos que todo el programa puede cambiar).

## Alternativa más simple

Crea una instancia al arrancar y pásala a todo lo que la necesite.

## Cómo se ve cuando se usa mal

Pruebas que fallan según el orden en que se ejecutan. Código que lee una variable global en vez de recibir lo que necesita. Errores ocultos por el orden de inicialización.

## Ejemplo mínimo

```python
def main() -> None:
    config = load_config()
    store = SqliteReadingStore(config.database_path)
    run_server(config, store)
```

## Referencias

- Original: Gamma, Helm, Johnson, Vlissides. Design Patterns. Addison-Wesley, 1994.
- Gratis, con los argumentos en contra: https://gameprogrammingpatterns.com/singleton.html
- Gratis: https://refactoring.guru/design-patterns/singleton
