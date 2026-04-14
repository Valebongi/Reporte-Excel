# Olympus Analytics - Documentacion

## Descripcion General

Modulo standalone que analiza el embudo de conversion de leads de LinkedIn, calcula tasas de conversion por estado y costo por etapa cruzando datos de marketing.

**Fuentes de datos:**
- `OlympusDB` (SQL Server) - leads, oportunidades, estados, productos
- Google Sheet de Marketing (`REP ABR`) - gasto USD por producto/semana

**Salida:**
- Google Sheet con 7 pestanas de reportes automaticos (cada 60 min)

---

## Hojas del Reporte

| # | Hoja | Descripcion | Documento |
|---|------|-------------|-----------|
| 1 | Resumen | KPIs globales del sistema | [01-resumen.md](01-resumen.md) |
| 2 | Embudo sobre Total | Tasa de cada estado sobre el total de oportunidades | [02-embudo-sobre-total.md](02-embudo-sobre-total.md) |
| 3 | Embudo Secuencial | Tasa de conversion paso a paso entre estados | [03-embudo-secuencial.md](03-embudo-secuencial.md) |
| 4 | Costo por Estado | Costo en USD cascadeado por las tasas de conversion | [04-costo-por-estado.md](04-costo-por-estado.md) |
| 5 | Estados Actuales | Distribucion del estado actual (no historico) | [05-estados-actuales.md](05-estados-actuales.md) |
| 6 | Embudo por Campana | Funnel desglosado por CampaignId de LinkedIn | [06-embudo-por-campana.md](06-embudo-por-campana.md) |
| 7 | Tendencia Diaria | Serie temporal de los ultimos 90 dias | [07-tendencia-diaria.md](07-tendencia-diaria.md) |

---

## Flujo de Datos

```
LinkedIn Ads
    |
    v
adm.LinkedIn_Lead (datos crudos)
    |
    v
DataProcessor (validacion, correccion telefono/pais)
    |
    +---> adm.LinkedIn_Lead_Correctos (validados)
    +---> adm.LinkedIn_Lead_Fallado (con errores)
    |
    v
SPImportarLinkedinCorrectos (stored procedure)
    |
    +---> adm.Persona (contacto deduplicado)
    +---> adm.PotencialCliente
    +---> adm.Oportunidad (con IdMigracion = LinkedIn_Lead_Correctos.Id)
    +---> adm.HistorialEstado (append-only, un registro por cambio de estado)
    |
    v
Analytics Module (este modulo)
    |
    +---> Lee SQL Server + Sheet de Marketing
    +---> Calcula embudos con NIVEL MAXIMO alcanzado (no "alguna vez paso por")
    +---> Calcula costos por cascada de tasas secuenciales
    +---> Escribe Google Sheet de reportes con formato
```

---

## Modelo de Calculo: Nivel Maximo

Las oportunidades **no siguen un camino lineal estricto**. Pueden saltar estados:
- `Reg -> Cal -> Conv` (salta Potencial, Promesa, Cobranza)
- `Reg -> Pot -> Pro -> Conv` (salta Calificado, Cobranza)

Para calcular correctamente el embudo, se usa el **nivel maximo alcanzado**:

| Nivel | Estado | IdOcurrencia |
|-------|--------|-------------|
| 1 | Registrado | 1 |
| 2 | Calificado | 2 |
| 3 | Potencial | 3 |
| 4 | Promesa | 4 |
| 5 | Cobranza | 5 (IdEstado=3) |
| 6 | Convertido | 6 (IdEstado=3) |

Si una opp llego a Convertido (nivel 6), cuenta como "al menos llego a" **todos** los niveles anteriores. Esto garantiza:
- Secuencia estrictamente decreciente: Reg >= Cal >= Pot >= Pro >= Cob >= Conv
- Todas las tasas secuenciales son <= 1.0

Los estados de salida (Perdido=7, NoCalificado=8) no participan del nivel - se cuentan aparte.

---

## Filtros Aplicados

1. **Solo leads trazables**: oportunidades donde `Oportunidad.IdMigracion` existe en `LinkedIn_Lead_Correctos`
2. **Excluir copias tecnicas**: `LeadId NOT LIKE '%-R'`
3. **Solo origen LinkedIn**: `Oportunidad.Origen = 'Linkedin'`

---

## Estilo Visual

- **Titulo**: azul muy oscuro, texto blanco bold, alto ampliado
- **Header**: azul oscuro, texto blanco bold, doble alto con wrap
- **Columnas de tasas**: fondo celeste claro
- **Columnas de costos**: fondo blanco
- **USD Invertido y Costo x Venta**: azul fuerte con texto blanco (destacados)
- **Producto**: negrita
- **Separadores entre productos**: gris claro
- **Bordes negros** en todas las celdas
- **Filtros** activos en todas las hojas

---

## Arquitectura Tecnica

| Componente | Archivo | Funcion |
|---|---|---|
| Configuracion | `config.py` | Variables de entorno y conexiones |
| Queries | `db.py` | Consultas SQL, calculos de embudo y costos |
| Sheets | `sheets_writer.py` | Lectura marketing + escritura reportes con formato |
| Scheduler | `main.py` | Orquestador con APScheduler (cada 60 min) |
| Deploy | `Dockerfile` + `docker-compose.yml` | Railway con PostgreSQL |
