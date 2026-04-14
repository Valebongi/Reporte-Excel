# Hoja 6: Embudo por Campana

## Proposito

Desglosa el embudo por **CampaignId de LinkedIn**. Permite evaluar el rendimiento de cada campana publicitaria individual.

## Columnas

| Columna | Tipo | Descripcion |
|---------|------|-------------|
| CampaignId | numero | ID de la campana en LinkedIn Ads |
| AccountId | numero | ID de la cuenta publicitaria |
| FormName | texto | Producto asociado |
| TotalLeads | numero | Leads crudos de esa campana |
| Correctos | numero | Leads validados |
| Fallados | numero | Leads con errores |
| Oportunidades | numero | Oportunidades creadas |
| Convertido | numero | Opps que alcanzaron nivel Convertido (historico) |
| Tasa Correccion | tasa | `Correctos / (Correctos + Fallados)` |
| Tasa Opp (s/correctos) | tasa | `Oportunidades / Correctos` |
| Tasa Conversion | tasa | `Convertido / Oportunidades` |

## Conexion CampaignId -> Oportunidad

El CampaignId solo existe en las tablas de leads. La conexion se hace via:

```
LinkedIn_Lead_Correctos.Id = Oportunidad.IdMigracion
```

## Calculo de Convertidos

Usa `MAX(CASE ...)` con nivel maximo para contar si la opp alcanzo Convertido:

```sql
MAX(CASE WHEN he.IdEstado = 3 AND he.IdOcurrencia = 6
         THEN 1 ELSE 0 END) AS r_conv
```

## Uso

- Comparar rendimiento entre campanas del mismo producto
- Identificar campanas con alta tasa de fallados
- Encontrar campanas con mejor tasa de conversion
