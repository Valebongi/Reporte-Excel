# Hoja 7: Tendencia Diaria

## Proposito

Serie temporal de los ultimos 90 dias. Permite ver la evolucion del pipeline dia a dia.

## Columnas

| Columna | Tipo | Descripcion |
|---------|------|-------------|
| Fecha | fecha | Dia (YYYY-MM-DD) |
| TotalLeads | numero | Leads crudos ingresados ese dia |
| Correctos | numero | Leads validados creados ese dia |
| Fallados | numero | Leads fallidos creados ese dia |
| Oportunidades | numero | Oportunidades creadas ese dia (trazables) |
| Convertidos | numero | Opps creadas ese dia que alcanzaron nivel Convertido |
| Tasa Correccion | tasa | `Correctos / (Correctos + Fallados)` del dia |

## Calculo

4 queries independientes agrupadas por fecha, combinadas con `pd.merge()`:

1. `Linkedin_lead` agrupado por `CreatedDate`
2. `LinkedIn_Lead_Correctos` agrupado por `FechaCreacion` (sin copias `-R`)
3. `LinkedIn_Lead_Fallado` agrupado por `FechaCreacion`
4. `Oportunidad` + `HistorialEstado` agrupado por `FechaCreacion` (solo trazables)

Los Convertidos usan `MAX(CASE ...)` para verificar si la opp alcanzo nivel Convertido.

## Uso

- Detectar picos y caidas en la generacion de leads
- Ver tendencias de conversion a lo largo del tiempo
- Monitorear dias con tasa de correccion baja
