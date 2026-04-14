# Hoja 2: Embudo sobre Total

## Proposito

Muestra para cada producto **que porcentaje del total de oportunidades alcanzo al menos cada nivel** del pipeline. Es el embudo clasico de conversion.

## Columnas

| Columna | Tipo | Descripcion |
|---------|------|-------------|
| Producto | texto | FormName / CodigoLinkedin del producto |
| Datos Ingresados | numero | Total leads crudos en `Linkedin_lead` |
| Datos Correctos | numero | Leads validados en `LinkedIn_Lead_Correctos` |
| Oportunidades | numero | Oportunidades creadas (trazables) |
| Tasa Correccion | tasa | `Correctos / (Correctos + Fallados)` |
| Tasa Opp (s/correctos) | tasa | `Oportunidades / Correctos` |
| Registrado | numero | Opps que alcanzaron al menos nivel 1 |
| % Registrado (s/total) | tasa | `Registrado / Oportunidades` (siempre 1.0) |
| Calificado | numero | Opps que alcanzaron al menos nivel 2 |
| % Calificado (s/total) | tasa | `Calificado / Oportunidades` |
| ... | ... | (igual para Potencial, Promesa, Cobranza, Convertido) |
| Perdido | numero | Opps que alguna vez pasaron por Perdido |
| No Calificado | numero | Opps que alguna vez pasaron por No Calificado |

## Modelo: Nivel Maximo Alcanzado

Las oportunidades pueden saltar estados (ej: Reg -> Cal -> Conv saltando Pot, Pro, Cob). Para evitar conteos incorrectos, se usa el **nivel maximo** que cada opp alcanzo:

```sql
OppMaxLevel AS (
    SELECT o.Id,
        MAX(CASE
            WHEN he.IdOcurrencia = 6 THEN 6  -- Convertido
            WHEN he.IdOcurrencia = 5 THEN 5  -- Cobranza
            WHEN he.IdOcurrencia = 4 THEN 4  -- Promesa
            WHEN he.IdOcurrencia = 3 THEN 3  -- Potencial
            WHEN he.IdOcurrencia = 2 THEN 2  -- Calificado
            WHEN he.IdOcurrencia = 1 THEN 1  -- Registrado
            ELSE 0
        END) AS MaxLevel
    FROM adm.Oportunidad o
    INNER JOIN adm.HistorialEstado he ON he.IdOportunidad = o.Id
    GROUP BY o.Id
)
```

Luego se cuenta "al menos llego a":
```sql
SUM(CASE WHEN MaxLevel >= 2 THEN 1 ELSE 0 END) AS Calificado
-- Si llego a nivel 4 (Promesa), cuenta para Calificado Y Potencial Y Promesa
```

## Resultado

Esto garantiza una secuencia **estrictamente decreciente**:
```
Registrado (100%) >= Calificado >= Potencial >= Promesa >= Cobranza >= Convertido
```

## Sanity Checks

- `% Registrado` siempre debe ser `1.0` (toda opp empieza en Registrado)
- `Registrado == Oportunidades` (misma verificacion)
- Los porcentajes **no suman 100%** porque son acumulativos (no excluyentes)

## Diferencia con el enfoque anterior

| Antes (incorrecto) | Ahora (correcto) |
|---|---|
| Contaba si la opp "alguna vez paso por" cada estado | Cuenta el nivel maximo alcanzado |
| Una opp Reg->Cal->Conv: solo contaba en Convertido | Ahora cuenta en Reg, Cal Y Conv |
| Tasas secuenciales podian ser > 1.0 | Siempre <= 1.0 |
| Opp que salta Pot inflaba Potencial respecto a Calificado | Secuencia estrictamente decreciente |
