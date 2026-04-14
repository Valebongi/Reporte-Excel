# Hoja 4: Costo por Estado

## Proposito

La hoja mas importante. Cruza el **gasto publicitario** con las **tasas de conversion secuenciales** para calcular cuanto cuesta que un dato llegue a cada etapa. El **Costo x Venta** es el costo real de adquisicion de un cliente.

## Modelo: Cascada de Tasas

El costo se calcula dividiendo el costo del estado anterior por la tasa de conversion al siguiente. Esto muestra **como cada tasa impacta el costo final**.

```
Costo x Lead      = USD Invertido / Leads
Costo x Correcto  = Costo x Lead     / Tasa Correccion
Costo x Opp       = Costo x Correcto / Tasa Opp
Costo x Calificado = Costo x Opp     / Tasa Reg->Cal
Costo x Potencial = Costo x Calificado / Tasa Cal->Pot
Costo x Promesa   = Costo x Potencial / Tasa Pot->Pro
Costo x Cobranza  = Costo x Promesa  / Tasa Pro->Cob
Costo x Venta     = Costo x Cobranza / Tasa Cob->Conv
```

## Columnas (alternan tasa -> costo)

| Columna | Tipo | Color |
|---------|------|-------|
| Producto | texto | blanco, negrita |
| **USD Invertido** | dinero | **azul fuerte** |
| Costo x Lead | dinero | blanco |
| Tasa Correccion | tasa | celeste |
| Costo x Correcto | dinero | blanco |
| Tasa Opp | tasa | celeste |
| Costo x Oportunidad | dinero | blanco |
| Tasa Reg->Cal | tasa | celeste |
| Costo x Calificado | dinero | blanco |
| Tasa Cal->Pot | tasa | celeste |
| Costo x Potencial | dinero | blanco |
| Tasa Pot->Pro | tasa | celeste |
| Costo x Promesa | dinero | blanco |
| Tasa Pro->Cob | tasa | celeste |
| Costo x Cobranza | dinero | blanco |
| Tasa Cob->Conv | tasa | celeste |
| **Costo x Venta** | dinero | **azul fuerte** |

## Fuente de USD Invertido

Se lee del Google Sheet de marketing:
- **Sheet**: `1inFEy0XbAsNNk2xh62rn02jlDJELGLTYA1qTNM1Qz2U`
- **Tab**: `REP ABR`
- **Columnas de USD por semana**: posiciones 23, 26, 29, 32, 35, 38, 41, 44, 47, 50, 53, 56
- **PROGRAMA** (col 1) = nuestro FormName
- Formato decimal con coma: `"52,84"` -> 52.84

Se suman todas las semanas por producto.

## Ejemplo real: PEPCONTROLFIN ($869 invertidos)

```
CPL:              $0.23
  / Tasa Corr (0.98)      -> Costo Correcto:    $0.23
  / Tasa Opp (0.81)       -> Costo Oportunidad:  $0.28
  / Tasa Reg->Cal (0.28)  -> Costo Calificado:   $1.00
  / Tasa Cal->Pot (0.19)  -> Costo Potencial:    $5.32
  / Tasa Pot->Pro (0.17)  -> Costo Promesa:      $30.59
  / Tasa Pro->Cob (0.57)  -> Costo Cobranza:     $53.53
  / Tasa Cob->Conv (0.88) -> COSTO X VENTA:      $61.18
```

## Por que cascada y no division directa?

`USD / Convertidos` da el mismo resultado, pero la cascada tiene ventajas:

1. **Muestra causa-efecto**: se ve que el mayor salto de costo esta en Reg->Cal (x3.5)
2. **Permite simulacion**: "si mejoramos Reg->Cal de 0.28 a 0.35, el costo x venta baja de $61 a $49"
3. **Identifica cuellos de botella**: la tasa mas baja es la que mas encarece el proceso

## Uso

- Comparar **costo por venta** entre productos
- Encontrar productos baratos de adquirir pero caros de convertir (problema de calidad de leads)
- Justificar presupuesto de marketing con datos concretos
- Priorizar mejoras: atacar la tasa mas baja tiene el mayor impacto en costo
