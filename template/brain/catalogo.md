# Catálogo de decisiones técnicas

Lo usa el agente arquitecto en `/iniciar-proyecto`. Cada fila se convierte en una respuesta del humano y, si aplica, en un ADR.

- **Obligatoria:** el proyecto no arranca sin ella; la puerta de verificación del arquitecto la exige.
- **Depende de:** qué respuestas hay que tener antes de preguntar esta.
- Si el humano ya trae una arquitectura definida, el arquitecto mapea esos documentos contra este catálogo y pregunta solo lo que falte.

## 0. Negocio (siempre primero: justifica todo lo demás)
| ID | Pregunta | Obligatoria | Depende de |
|---|---|---|---|
| N1 | ¿Qué hace el producto y qué problema resuelve? | Sí | — |
| N2 | ¿Quién lo usa y desde dónde (web, móvil, API de terceros)? | Sí | — |
| N3 | ¿Cuántos usuarios o eventos esperas al lanzar y en 12 meses? | Sí | — |
| N4 | ¿Trabajas solo o con un equipo? ¿Qué lenguajes ya dominan? | Sí | — |
| N5 | ¿Presupuesto mensual de infraestructura? | Sí | — |
| N6 | ¿Hay datos personales o regulados (pagos, salud, menores)? | Sí | — |
| N7 | ¿Integraciones externas obligatorias (APIs, webhooks)? | Sí | N1 |

## 1. Base
| ID | Pregunta | Obligatoria | Depende de |
|---|---|---|---|
| B1 | Lenguaje(s) y versión exacta | Sí | N4 |
| B2 | Gestor de paquetes y de versiones del runtime | Sí | B1 |
| B3 | Monorepo o repos separados; estructura raíz (backend/, frontend/…) | Sí | N2 |
| B4 | Convenciones de nombres e idioma del código | Sí | — |

## 2. Diseño
| ID | Pregunta | Obligatoria | Depende de |
|---|---|---|---|
| D1 | Arquitectura (hexagonal, capas, limpia, modular…) y mapa de carpetas | Sí | B3 |
| D2 | Reglas de dependencia entre capas y cómo se verifican con una herramienta | Sí | D1 |
| D3 | Patrones de diseño acordados (repositorio, casos de uso, eventos…) | No | D1 |
| D4 | Manejo de errores (excepciones de dominio, códigos, formato de respuesta) | Sí | D1 |

## 3. API
| ID | Pregunta | Obligatoria | Depende de |
|---|---|---|---|
| A1 | Estilo (REST, GraphQL, gRPC, eventos) | Sí | N2, N7 |
| A2 | API-first: ¿el contrato (OpenAPI, esquema) se escribe antes del código? | Sí | A1 |
| A3 | Versionado de la API y compatibilidad | No | A1 |
| A4 | Validación de entradas (librería y dónde se valida) | Sí | B1 |

## 4. Datos
| ID | Pregunta | Obligatoria | Depende de |
|---|---|---|---|
| T1 | Base de datos y hosting | Sí | N3, N5 |
| T2 | ORM o consultas directas | Sí | B1, T1 |
| T3 | Migraciones (herramienta y regla: nunca editar una aplicada) | Sí | T1 |
| T4 | Datos de prueba (seeds, fábricas de datos) | No | T1 |
| T5 | Colas o trabajos en segundo plano | No | N3, N7 |
| T6 | Caché | No | N3 |

## 5. Frontend (si aplica)
| ID | Pregunta | Obligatoria | Depende de |
|---|---|---|---|
| F1 | Framework y modo de render (SPA, SSR) | Sí si hay UI | N2 |
| F2 | Estilos y librería de componentes | Sí si hay UI | F1 |
| F3 | Estado y obtención de datos | Sí si hay UI | F1, A1 |
| F4 | Tiempo real (websockets, SSE) | No | N1 |
| F5 | Accesibilidad e idiomas | No | N2 |

## 6. Seguridad
| ID | Pregunta | Obligatoria | Depende de |
|---|---|---|---|
| S1 | Autenticación (proveedor o propia) | Sí | N2 |
| S2 | Autorización (roles, permisos, multi-cliente) | Sí | S1 |
| S3 | Manejo de secretos (`.env`, gestor de secretos) | Sí | — |
| S4 | Escaneo de dependencias y análisis estático de seguridad | Sí | B1 |

## 7. Calidad (estas respuestas son las puertas deterministas de la fábrica)
| ID | Pregunta | Obligatoria | Depende de |
|---|---|---|---|
| Q1 | Framework de tests y comando exacto | Sí | B1 |
| Q2 | Tipos de test: unitario, integración, e2e; cobertura mínima | Sí | Q1 |
| Q3 | Linter y formateador, comando exacto | Sí | B1 |
| Q4 | Verificación de tipos, comando exacto | Sí si el lenguaje lo permite | B1 |
| Q5 | Test de arquitectura (reglas de D2) | Sí | D2 |

## 8. Operación
| ID | Pregunta | Obligatoria | Depende de |
|---|---|---|---|
| O1 | Docker y docker compose para desarrollo local | Sí | T1 |
| O2 | CI (proveedor; corre las mismas puertas que la fábrica) | Sí | Q1–Q5 |
| O3 | Hosting y despliegue (CD) | Sí | N5 |
| O4 | Entornos (dev, staging, prod) y variables por entorno | Sí | O3 |

## 9. Observabilidad
| ID | Pregunta | Obligatoria | Depende de |
|---|---|---|---|
| V1 | Logs estructurados | Sí | — |
| V2 | Captura de errores (tipo Sentry); será una entrada de la fábrica | Sí | O3 |
| V3 | Métricas y alertas | No | O3 |

## 10. Equipo y repositorio
| ID | Pregunta | Obligatoria | Depende de |
|---|---|---|---|
| E1 | Estrategia de ramas (la fábrica usa `factory/T-xxx` → `main`) | Sí | — |
| E2 | Formato de commits (convencionales) | Sí | — |
| E3 | Versionado del producto (semver) y changelog | No | — |
| E4 | Licencia | No | — |
| E5 | Documentación (README, contrato de API, ADRs) | Sí | — |

## 11. Riesgo (configura `factory/riesgo.json`)
| ID | Pregunta | Obligatoria | Depende de |
|---|---|---|---|
| R1 | Rutas críticas que siempre requieren aprobación humana (migraciones, auth, pagos, núcleo de dominio) | Sí | D1, T3, S1 |
| R2 | Rutas de cambio menor que pueden fusionarse solas (textos, estilos, docs) | Sí | D1 |
| R3 | Máximo de líneas cambiadas para considerar un cambio menor | Sí | — |
