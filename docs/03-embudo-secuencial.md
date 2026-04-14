# Hoja 3: Embudo Secuencial

## Proposito

Muestra la **tasa de conversion paso a paso**: de los que alcanzaron un nivel, que porcentaje alcanzo el siguiente. Mide la eficiencia de cada transicion del pipeline.

## Columnas

| Columna | Tipo | Descripcion |
|---------|------|-------------|
| Producto | texto | FormName |
| Oportunidades | numero | Total oportunidades |
| Registrado | numero | Al menos nivel 1 |
| Calificado | numero | Al menos nivel 2 |
| **Tasa Reg->Cal** | tasa | `Calificado / Registrado` |
| Potencial | numero | Al menos nivel 3 |
| **Tasa Cal->Pot** | tasa | `Potencial / Calificado` |
| Promesa | numero | Al menos nivel 4 |
| **Tasa Pot->Pro** | tasa | `Promesa / Potencial` |
| Cobranza | numero | Al menos nivel 5 |
| **Tasa Pro->Cob** | tasa | `Cobranza / Promesa` |
| Convertido | numero | Al menos nivel 6 |
| **Tasa Cob->Conv** | tasa | `Convertido / Cobranza` |

## Calculo

Usa los mismos conteos de nivel maximo que "Embudo sobre Total" (query compartida `_get_raw_funnel()`). La diferencia es el **denominador**: cada tasa divide por el nivel anterior.

```
Tasa Reg->Cal  = Al menos Calificado / Al menos Registrado
Tasa Cal->Pot  = Al menos Potencial  / Al menos Calificado
Tasa Pot->Pro  = Al menos Promesa    / Al menos Potencial
Tasa Pro->Cob  = Al menos Cobranza   / Al menos Promesa
Tasa Cob->Conv = Al menos Convertido / Al menos Cobranza
```

### Ejemplo real: PEPCONTROLFIN

```
Registrado:  3,065
Calificado:    856   -> Tasa Reg->Cal = 856/3065  = 0.2793 (27.9%)
Potencial:     161   -> Tasa Cal->Pot = 161/856   = 0.1881 (18.8%)
Promesa:        28   -> Tasa Pot->Pro = 28/161    = 0.1739 (17.4%)
Cobranza:       16   -> Tasa Pro->Cob = 16/28     = 0.5714 (57.1%)
Convertido:     14   -> Tasa Cob->Conv = 14/16    = 0.8750 (87.5%)
```

## Garantia: Tasas siempre <= 1.0

Como los conteos usan "al menos alcanzo nivel X" (acumulativo), la secuencia es estrictamente decreciente. Por lo tanto, cada denominador es siempre >= al numerador, y las tasas nunca superan 1.0.

## Interpretacion

- **Tasa baja** (ej: Reg->Cal = 0.28): muchos se pierden en esta transicion. Es un cuello de botella.
- **Tasa alta** (ej: Cob->Conv = 0.87): los que llegan a cobro casi siempre convierten.
- **Donde invertir esfuerzo**: mejorar las tasas mas bajas tiene el mayor impacto en el costo final.

## Diferencia con "Embudo sobre Total"

| Aspecto | Sobre Total | Secuencial |
|---------|-------------|------------|
| Denominador | Total de oportunidades | Nivel anterior |
| Pregunta | "Que % del total llego a este nivel?" | "De los que llegaron al nivel anterior, que % avanzo?" |
| Uso | Vision general del embudo | Diagnostico de cuellos de botella |
