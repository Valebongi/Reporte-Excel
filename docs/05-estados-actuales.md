# Hoja 5: Estados Actuales

## Proposito

Muestra la **distribucion del estado ACTUAL** de las oportunidades. Responde: "ahora mismo, cuantas oportunidades estan en cada estado?"

## Diferencia clave con las hojas de embudo

| Hojas 2 y 3 (Embudo) | Hoja 5 (Estados Actuales) |
|---|---|
| Usa nivel maximo alcanzado (acumulativo) | Usa el ultimo estado (actual) |
| Una opp puede contar en varios niveles | Una opp cuenta en **un solo** estado |
| Los numeros no suman el total | Los numeros **suman exactamente el total** |

## Columnas

| Columna | Descripcion |
|---------|-------------|
| FormName | Producto |
| TotalOpp | Total de oportunidades |
| Registrado | Opps cuyo ultimo estado es Registrado |
| Calificado | Opps cuyo ultimo estado es Calificado |
| Potencial, Promesa, Cobranza, Convertido | Idem |
| Perdido | Opps cuyo ultimo estado es Perdido |
| NoCalificado | Opps cuyo ultimo estado es No Calificado |
| Corporativo, VentaCruzada, Seguimiento | Estados especiales |

## Calculo

Usa `CROSS APPLY (SELECT TOP 1 ... ORDER BY he.Id DESC)` para obtener **solo el ultimo** HistorialEstado:

```sql
CROSS APPLY (
    SELECT TOP 1 he.IdEstado, he.IdOcurrencia
    FROM adm.HistorialEstado he
    WHERE he.IdOportunidad = o.Id
    ORDER BY he.Id DESC
) lastHe
```

## Uso

- Ver cuantas oportunidades estan **pendientes** (Registrado = sin contactar)
- Ver cuantas estan **en proceso** (Calificado, Potencial, Promesa)
- Ver cuantas ya **cerraron** (Convertido, Perdido, No Calificado)
- Verificacion: la suma de todos los estados = TotalOpp
