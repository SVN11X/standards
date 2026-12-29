[Read this page in English](index.md)

# Índice de patrones

Un patrón es una solución conocida a un problema que se repite al programar. Significado de cada estado:

- use (usar): está bien cuando el problema existe. Aun así necesita un registro de decisión (una nota que explica por qué).
- avoid (evitar): úsalo solo con una razón fuerte, escrita en un registro de decisión.
- planned (planeado): todavía no tiene ficha. Pregunta al dueño antes de usarlo.

| Patrón | Familia | Perfiles | Estado | Ficha |
|--------|---------|----------|--------|-------|
| State (estado) | de comportamiento | web, software, hardware | use (usar) | [state.es.md](state.es.md) |
| Observer (observador) | de comportamiento | web, software, hardware | use (usar) | [observer.es.md](observer.es.md) |
| Strategy (estrategia) | de comportamiento | software, data-ai | use (usar) | [strategy.es.md](strategy.es.md) |
| Adapter (adaptador) | estructural | software, data-ai | use (usar) | [adapter.es.md](adapter.es.md) |
| Facade (fachada) | estructural | web, software | use (usar) | [facade.es.md](facade.es.md) |
| Repository (repositorio) | de dominio | software, data-ai | use (usar) | [repository.es.md](repository.es.md) |
| Singleton (instancia única) | de creación | software | avoid (evitar) | [singleton.es.md](singleton.es.md) |
| Medallion layers (capas medallón) | datos | data-ai | use (usar) | [medallion.es.md](medallion.es.md) |
| Hardware abstraction layer (capa de abstracción del hardware) | sistemas embebidos | hardware | use (usar) | [hal.es.md](hal.es.md) |
| Double buffer (doble búfer) | orientado a datos | hardware, software | use (usar) | [double-buffer.es.md](double-buffer.es.md) |
| Factory Method (método fábrica) | de creación | software | planned (planeado) | |
| Builder (constructor) | de creación | software | planned (planeado) | |
| Decorator (decorador) | estructural | software | planned (planeado) | |
| Aggregate (agregado) | de dominio | software | planned (planeado) | |
| Domain events (eventos de dominio) | de dominio | software | planned (planeado) | |
| CQRS (separar las consultas de los cambios) | de dominio | software | planned (planeado) | |
| Event Sourcing (guardar el historial de eventos) | de dominio | software | planned (planeado) | |
| Entity Component System (entidades, componentes y sistemas) | orientado a datos | software | planned (planeado) | |
| Structure of Arrays (estructura de arreglos) | orientado a datos | software | planned (planeado) | |
