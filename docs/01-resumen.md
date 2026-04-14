# Hoja 1: Resumen

## Proposito

Dashboard de KPIs globales. Vista rapida del estado general del pipeline.

## Metricas

| Metrica | Calculo | Ejemplo |
|---------|---------|---------|
| **Total Leads** | `COUNT(*)` de `adm.Linkedin_lead` | 40,520 |
| **Correctos** | `COUNT(*)` de `LinkedIn_Lead_Correctos` (sin copias `-R`) | 39,354 |
| **Fallados** | `COUNT(*)` de `LinkedIn_Lead_Fallado` | 1,162 |
| **Tasa Correccion** | `Correctos / (Correctos + Fallados)` | 0.9713 |
| **Oportunidades** | `COUNT(*)` de oportunidades trazables a nuestros correctos | 37,965 |
| **Tasa Opp (s/correctos)** | `Oportunidades / Correctos` | 0.9647 |
| **Convertidos** | Opps que **alguna vez** tuvieron `IdEstado=3, IdOcurrencia=6` | 72 |
| **Tasa Conversion** | `Convertidos / Oportunidades` | 0.0019 |

## Notas

- La **Tasa Correccion** mide la calidad de los datos que llegan de LinkedIn
- La **Tasa Opp** mide cuantos datos correctos generan una oportunidad real (no duplicados)
- **Convertidos** cuenta historico: si una opp paso por Convertido en algun momento, cuenta
- Se actualiza con timestamp de `Ultima Actualizacion`

## Query

```sql
SELECT
    (SELECT COUNT(*) FROM adm.Linkedin_lead) AS TotalLeads,
    (SELECT COUNT(*) FROM adm.LinkedIn_Lead_Correctos
     WHERE LeadId NOT LIKE '%-R') AS TotalCorrectos,
    (SELECT COUNT(*) FROM adm.LinkedIn_Lead_Fallado) AS TotalFallados,
    -- Oportunidades trazables
    (SELECT COUNT(*) FROM adm.Oportunidad o
     WHERE o.Origen = 'Linkedin'
       AND EXISTS (SELECT 1 FROM adm.LinkedIn_Lead_Correctos lc
                   WHERE lc.Id = o.IdMigracion AND lc.LeadId NOT LIKE '%-R')
    ) AS TotalOportunidades,
    -- Convertidos historicos
    (SELECT COUNT(*) FROM adm.Oportunidad o
     WHERE o.Origen = 'Linkedin'
       AND EXISTS (...trazable...)
       AND EXISTS (SELECT 1 FROM adm.HistorialEstado he
                   WHERE he.IdOportunidad = o.Id
                     AND he.IdEstado = 3 AND he.IdOcurrencia = 6)
    ) AS TotalConvertidos
```
