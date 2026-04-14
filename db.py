import logging
from datetime import datetime, timedelta

import pandas as pd
from sqlalchemy import create_engine, text

from config import DB_CONFIG

logger = logging.getLogger(__name__)

_EXCL_COPIAS = "AND lc.LeadId NOT LIKE '%-R'"

_OPP_TRAZABLE = """
    INNER JOIN adm.LinkedIn_Lead_Correctos lc_trace
        ON lc_trace.Id = o.IdMigracion AND lc_trace.LeadId NOT LIKE '%-R'
"""
_OPP_TRAZABLE_EXISTS = """
    AND EXISTS (
        SELECT 1 FROM adm.LinkedIn_Lead_Correctos lc_t
        WHERE lc_t.Id = o.IdMigracion AND lc_t.LeadId NOT LIKE '%-R'
    )
"""

# CTE reutilizable: nivel maximo alcanzado por cada opp en el pipeline
# Nivel: 1=Reg, 2=Cal, 3=Pot, 4=Pro, 5=Cob, 6=Conv
# Salidas: 7=Perd, 8=NoCal (no participan del nivel maximo del pipeline)
_OPP_MAX_LEVEL = f"""
    OppMaxLevel AS (
        SELECT
            o.Id AS OppId,
            p.CodigoLinkedin AS FormName,
            MAX(CASE
                WHEN he.IdOcurrencia = 6 THEN 6
                WHEN he.IdOcurrencia = 5 THEN 5
                WHEN he.IdOcurrencia = 4 THEN 4
                WHEN he.IdOcurrencia = 3 THEN 3
                WHEN he.IdOcurrencia = 2 THEN 2
                WHEN he.IdOcurrencia = 1 THEN 1
                ELSE 0
            END) AS MaxLevel,
            MAX(CASE WHEN he.IdOcurrencia = 7 THEN 1 ELSE 0 END) AS fue_perdido,
            MAX(CASE WHEN he.IdOcurrencia = 8 THEN 1 ELSE 0 END) AS fue_nocalificado
        FROM adm.Oportunidad o
        INNER JOIN adm.Producto p ON p.Id = o.IdProducto
        {_OPP_TRAZABLE}
        INNER JOIN adm.HistorialEstado he ON he.IdOportunidad = o.Id
        WHERE o.Origen = N'Linkedin'
        GROUP BY o.Id, p.CodigoLinkedin
    ),
    OppAgg AS (
        SELECT
            FormName,
            COUNT(*) AS TotalOpp,
            SUM(CASE WHEN MaxLevel >= 1 THEN 1 ELSE 0 END) AS Registrado,
            SUM(CASE WHEN MaxLevel >= 2 THEN 1 ELSE 0 END) AS Calificado,
            SUM(CASE WHEN MaxLevel >= 3 THEN 1 ELSE 0 END) AS Potencial,
            SUM(CASE WHEN MaxLevel >= 4 THEN 1 ELSE 0 END) AS Promesa,
            SUM(CASE WHEN MaxLevel >= 5 THEN 1 ELSE 0 END) AS Cobranza,
            SUM(CASE WHEN MaxLevel >= 6 THEN 1 ELSE 0 END) AS Convertido,
            SUM(fue_perdido) AS Perdido,
            SUM(fue_nocalificado) AS NoCalificado
        FROM OppMaxLevel
        GROUP BY FormName
    )
"""


def get_engine():
    driver = DB_CONFIG["driver"].replace(" ", "+")
    conn_str = (
        f"mssql+pyodbc://{DB_CONFIG['username']}:{DB_CONFIG['password']}"
        f"@{DB_CONFIG['server']}/{DB_CONFIG['database']}"
        f"?driver={driver}&TrustServerCertificate=yes"
    )
    return create_engine(conn_str, pool_pre_ping=True, pool_recycle=1800)


def _safe_div(a, b):
    return (a / b).round(4).where(b > 0, 0.0)


def _get_raw_funnel(engine) -> pd.DataFrame:
    """Query base compartida para ambas perspectivas del embudo."""
    sql = text(f"""
        WITH LeadCounts AS (
            SELECT FormName, COUNT(*) AS TotalLeads
            FROM adm.Linkedin_lead
            GROUP BY FormName
        ),
        CorrectoCounts AS (
            SELECT lc.FormName, COUNT(*) AS TotalCorrectos
            FROM adm.LinkedIn_Lead_Correctos lc
            WHERE 1=1 {_EXCL_COPIAS}
            GROUP BY lc.FormName
        ),
        FalladoCounts AS (
            SELECT FormName, COUNT(*) AS TotalFallados
            FROM adm.LinkedIn_Lead_Fallado
            GROUP BY FormName
        ),
        {_OPP_MAX_LEVEL}
        SELECT
            COALESCE(oa.FormName, lc.FormName, cc.FormName, fc.FormName) AS FormName,
            ISNULL(lc.TotalLeads, 0)      AS _leads,
            ISNULL(cc.TotalCorrectos, 0)   AS _correctos,
            ISNULL(fc.TotalFallados, 0)    AS _fallados,
            ISNULL(oa.TotalOpp, 0)         AS _opp,
            ISNULL(oa.Registrado, 0)       AS _registrado,
            ISNULL(oa.Calificado, 0)       AS _calificado,
            ISNULL(oa.Potencial, 0)        AS _potencial,
            ISNULL(oa.Promesa, 0)          AS _promesa,
            ISNULL(oa.Cobranza, 0)         AS _cobranza,
            ISNULL(oa.Convertido, 0)       AS _convertido,
            ISNULL(oa.Perdido, 0)          AS _perdido,
            ISNULL(oa.NoCalificado, 0)     AS _nocalificado
        FROM OppAgg oa
        FULL OUTER JOIN LeadCounts lc    ON lc.FormName = oa.FormName
        FULL OUTER JOIN CorrectoCounts cc ON cc.FormName = COALESCE(oa.FormName, lc.FormName)
        FULL OUTER JOIN FalladoCounts fc  ON fc.FormName = COALESCE(oa.FormName, lc.FormName, cc.FormName)
        ORDER BY ISNULL(lc.TotalLeads, 0) DESC
    """)
    with engine.connect() as conn:
        return pd.read_sql(sql, conn)


# ── Embudo sobre Total ──────────────────────────────────────────────────────

def get_funnel_sobre_total(engine) -> pd.DataFrame:
    raw = _get_raw_funnel(engine)
    validados = raw["_correctos"] + raw["_fallados"]
    opp = raw["_opp"]

    df = pd.DataFrame()
    df["Producto"] = raw["FormName"]
    df["Datos Ingresados"] = raw["_leads"]
    df["Datos Correctos"] = raw["_correctos"]
    df["Oportunidades"] = raw["_opp"]
    df["Tasa Correccion"] = _safe_div(raw["_correctos"], validados)
    df["Tasa Opp (s/correctos)"] = _safe_div(opp, raw["_correctos"])
    # Cada estado sobre el total de oportunidades
    df["Registrado"] = raw["_registrado"]
    df["% Registrado (s/total)"] = _safe_div(raw["_registrado"], opp)
    df["Calificado"] = raw["_calificado"]
    df["% Calificado (s/total)"] = _safe_div(raw["_calificado"], opp)
    df["Potencial"] = raw["_potencial"]
    df["% Potencial (s/total)"] = _safe_div(raw["_potencial"], opp)
    df["Promesa"] = raw["_promesa"]
    df["% Promesa (s/total)"] = _safe_div(raw["_promesa"], opp)
    df["Cobranza"] = raw["_cobranza"]
    df["% Cobranza (s/total)"] = _safe_div(raw["_cobranza"], opp)
    df["Convertido"] = raw["_convertido"]
    df["% Convertido (s/total)"] = _safe_div(raw["_convertido"], opp)
    df["Perdido"] = raw["_perdido"]
    df["% Perdido (s/total)"] = _safe_div(raw["_perdido"], opp)
    df["No Calificado"] = raw["_nocalificado"]
    df["% No Calificado (s/total)"] = _safe_div(raw["_nocalificado"], opp)
    return df


# ── Embudo Secuencial ────────────────────────────────────────────────────────

def get_funnel_secuencial(engine) -> pd.DataFrame:
    raw = _get_raw_funnel(engine)

    df = pd.DataFrame()
    df["Producto"] = raw["FormName"]
    df["Oportunidades"] = raw["_opp"]
    df["Registrado"] = raw["_registrado"]
    df["Calificado"] = raw["_calificado"]
    df["Tasa Reg->Cal"] = _safe_div(raw["_calificado"], raw["_registrado"])
    df["Potencial"] = raw["_potencial"]
    df["Tasa Cal->Pot"] = _safe_div(raw["_potencial"], raw["_calificado"])
    df["Promesa"] = raw["_promesa"]
    df["Tasa Pot->Pro"] = _safe_div(raw["_promesa"], raw["_potencial"])
    df["Cobranza"] = raw["_cobranza"]
    df["Tasa Pro->Cob"] = _safe_div(raw["_cobranza"], raw["_promesa"])
    df["Convertido"] = raw["_convertido"]
    df["Tasa Cob->Conv"] = _safe_div(raw["_convertido"], raw["_cobranza"])
    return df


# ── Estados Actuales (distribucion del estado ACTUAL, no historico) ──────────

def get_states_by_product(engine) -> pd.DataFrame:
    sql = text(f"""
        SELECT
            p.CodigoLinkedin AS FormName,
            COUNT(DISTINCT o.Id) AS TotalOpp,
            COUNT(DISTINCT CASE WHEN lastHe.IdOcurrencia = 1 THEN o.Id END) AS Registrado,
            COUNT(DISTINCT CASE WHEN lastHe.IdOcurrencia = 2 THEN o.Id END) AS Calificado,
            COUNT(DISTINCT CASE WHEN lastHe.IdOcurrencia = 3 THEN o.Id END) AS Potencial,
            COUNT(DISTINCT CASE WHEN lastHe.IdOcurrencia = 4 THEN o.Id END) AS Promesa,
            COUNT(DISTINCT CASE WHEN lastHe.IdEstado = 3 AND lastHe.IdOcurrencia = 5 THEN o.Id END) AS Cobranza,
            COUNT(DISTINCT CASE WHEN lastHe.IdEstado = 3 AND lastHe.IdOcurrencia = 6 THEN o.Id END) AS Convertido,
            COUNT(DISTINCT CASE WHEN lastHe.IdOcurrencia = 7 THEN o.Id END) AS Perdido,
            COUNT(DISTINCT CASE WHEN lastHe.IdOcurrencia = 8 THEN o.Id END) AS NoCalificado,
            COUNT(DISTINCT CASE WHEN lastHe.IdOcurrencia = 9 THEN o.Id END) AS Corporativo,
            COUNT(DISTINCT CASE WHEN lastHe.IdOcurrencia = 10 THEN o.Id END) AS VentaCruzada,
            COUNT(DISTINCT CASE WHEN lastHe.IdOcurrencia = 11 THEN o.Id END) AS Seguimiento
        FROM adm.Oportunidad o
        INNER JOIN adm.Producto p ON p.Id = o.IdProducto
        {_OPP_TRAZABLE}
        CROSS APPLY (
            SELECT TOP 1 he.IdEstado, he.IdOcurrencia
            FROM adm.HistorialEstado he
            WHERE he.IdOportunidad = o.Id
            ORDER BY he.Id DESC
        ) lastHe
        WHERE o.Origen = N'Linkedin'
        GROUP BY p.CodigoLinkedin
        ORDER BY COUNT(DISTINCT o.Id) DESC
    """)
    with engine.connect() as conn:
        return pd.read_sql(sql, conn)


# ── Embudo por Campana (historico) ───────────────────────────────────────────

def get_funnel_by_campaign(engine) -> pd.DataFrame:
    sql = text(f"""
        WITH CampaignLeads AS (
            SELECT CampaignId, AccountId, FormName, COUNT(*) AS TotalLeads
            FROM adm.Linkedin_lead
            GROUP BY CampaignId, AccountId, FormName
        ),
        CampaignCorrectos AS (
            SELECT lc.CampaignId, lc.FormName, COUNT(*) AS TotalCorrectos
            FROM adm.LinkedIn_Lead_Correctos lc
            WHERE 1=1 {_EXCL_COPIAS}
            GROUP BY lc.CampaignId, lc.FormName
        ),
        CampaignFallados AS (
            SELECT CampaignId, FormName, COUNT(*) AS TotalFallados
            FROM adm.LinkedIn_Lead_Fallado
            GROUP BY CampaignId, FormName
        ),
        CampaignOppReached AS (
            SELECT
                o.Id AS OppId,
                lc.CampaignId,
                lc.FormName,
                MAX(CASE WHEN he.IdEstado = 3 AND he.IdOcurrencia = 6 THEN 1 ELSE 0 END) AS r_conv
            FROM adm.Oportunidad o
            INNER JOIN adm.LinkedIn_Lead_Correctos lc ON lc.Id = o.IdMigracion
            INNER JOIN adm.HistorialEstado he ON he.IdOportunidad = o.Id
            WHERE o.Origen = N'Linkedin' {_EXCL_COPIAS}
            GROUP BY o.Id, lc.CampaignId, lc.FormName
        ),
        CampaignOpps AS (
            SELECT CampaignId, FormName,
                   COUNT(*) AS TotalOportunidades,
                   SUM(r_conv) AS Convertido
            FROM CampaignOppReached
            GROUP BY CampaignId, FormName
        )
        SELECT
            COALESCE(co.CampaignId, cl.CampaignId, cc.CampaignId, cf.CampaignId) AS CampaignId,
            cl.AccountId,
            COALESCE(co.FormName, cl.FormName, cc.FormName, cf.FormName)           AS FormName,
            ISNULL(cl.TotalLeads, 0)           AS TotalLeads,
            ISNULL(cc.TotalCorrectos, 0)       AS Correctos,
            ISNULL(cf.TotalFallados, 0)        AS Fallados,
            ISNULL(co.TotalOportunidades, 0)   AS Oportunidades,
            ISNULL(co.Convertido, 0)           AS Convertido
        FROM CampaignLeads cl
        LEFT JOIN CampaignCorrectos cc ON cc.CampaignId = cl.CampaignId AND cc.FormName = cl.FormName
        LEFT JOIN CampaignFallados cf  ON cf.CampaignId = cl.CampaignId AND cf.FormName = cl.FormName
        LEFT JOIN CampaignOpps co      ON co.CampaignId = cl.CampaignId AND co.FormName = cl.FormName
        ORDER BY cl.TotalLeads DESC
    """)
    with engine.connect() as conn:
        df = pd.read_sql(sql, conn)

    validados = df["Correctos"] + df["Fallados"]
    df["Tasa Correccion"] = _safe_div(df["Correctos"], validados)
    df["Tasa Opp (s/correctos)"] = _safe_div(df["Oportunidades"], df["Correctos"])
    df["Tasa Conversion"] = _safe_div(df["Convertido"], df["Oportunidades"])
    return df


# ── Tendencia Diaria (convertidos historicos) ────────────────────────────────

def get_daily_trend(engine, days: int = 90) -> pd.DataFrame:
    cutoff = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")

    with engine.connect() as conn:
        leads = pd.read_sql(text(f"""
            SELECT CAST(CreatedDate AS DATE) AS Fecha, COUNT(*) AS TotalLeads
            FROM adm.Linkedin_lead
            WHERE CreatedDate >= '{cutoff}'
            GROUP BY CAST(CreatedDate AS DATE)
        """), conn)

        correctos = pd.read_sql(text(f"""
            SELECT CAST(lc.FechaCreacion AS DATE) AS Fecha, COUNT(*) AS Correctos
            FROM adm.LinkedIn_Lead_Correctos lc
            WHERE lc.FechaCreacion >= '{cutoff}' {_EXCL_COPIAS}
            GROUP BY CAST(lc.FechaCreacion AS DATE)
        """), conn)

        fallados = pd.read_sql(text(f"""
            SELECT CAST(FechaCreacion AS DATE) AS Fecha, COUNT(*) AS Fallados
            FROM adm.LinkedIn_Lead_Fallado
            WHERE FechaCreacion >= '{cutoff}'
            GROUP BY CAST(FechaCreacion AS DATE)
        """), conn)

        opps = pd.read_sql(text(f"""
            SELECT CAST(o.FechaCreacion AS DATE) AS Fecha,
                   COUNT(*) AS Oportunidades,
                   SUM(CASE WHEN conv.reached = 1 THEN 1 ELSE 0 END) AS Convertidos
            FROM adm.Oportunidad o
            CROSS APPLY (
                SELECT MAX(CASE WHEN he.IdEstado = 3 AND he.IdOcurrencia = 6 THEN 1 ELSE 0 END) AS reached
                FROM adm.HistorialEstado he
                WHERE he.IdOportunidad = o.Id
            ) conv
            WHERE o.Origen = N'Linkedin'
              AND o.FechaCreacion >= '{cutoff}'
              {_OPP_TRAZABLE_EXISTS}
            GROUP BY CAST(o.FechaCreacion AS DATE)
        """), conn)

    df = leads
    for other in [correctos, fallados, opps]:
        if not other.empty:
            df = df.merge(other, on="Fecha", how="outer")
    df = df.fillna(0).sort_values("Fecha")

    for col in ["TotalLeads", "Correctos", "Fallados", "Oportunidades", "Convertidos"]:
        if col in df.columns:
            df[col] = df[col].astype(int)

    validados = df.get("Correctos", 0) + df.get("Fallados", 0)
    df["Tasa Correccion"] = (df.get("Correctos", 0) / validados).round(4).where(validados > 0, 0)
    return df


# ── Inversion por Producto ───────────────────────────────────────────────────

def get_investment_summary(engine) -> pd.DataFrame:
    sql = text(f"""
        SELECT
            p.CodigoLinkedin AS FormName,
            p.Nombre AS NombreProducto,
            p.CodigoLanzamiento,
            p.CostoBase,
            COUNT(DISTINCT i.IdOportunidad) AS OppConInversion,
            SUM(i.CostoTotal) AS IngresoTotal,
            SUM(i.CostoOfrecido) AS IngresoOfrecido,
            AVG(i.DescuentoPorcentaje) AS DescuentoPromedio
        FROM adm.Inversion i
        INNER JOIN adm.Oportunidad o ON o.Id = i.IdOportunidad
        INNER JOIN adm.Producto p ON p.Id = o.IdProducto
        {_OPP_TRAZABLE}
        WHERE o.Origen = N'Linkedin'
        GROUP BY p.CodigoLinkedin, p.Nombre, p.CodigoLanzamiento, p.CostoBase
        ORDER BY SUM(i.CostoTotal) DESC
    """)
    with engine.connect() as conn:
        return pd.read_sql(sql, conn)


# ── Resumen Global (convertidos historicos) ──────────────────────────────────

def get_summary(engine) -> dict:
    sql = text(f"""
        SELECT
            (SELECT COUNT(*) FROM adm.Linkedin_lead) AS TotalLeads,
            (SELECT COUNT(*) FROM adm.LinkedIn_Lead_Correctos lc WHERE 1=1 {_EXCL_COPIAS}) AS TotalCorrectos,
            (SELECT COUNT(*) FROM adm.LinkedIn_Lead_Fallado) AS TotalFallados,
            (SELECT COUNT(*)
             FROM adm.Oportunidad o
             WHERE o.Origen = N'Linkedin'
               {_OPP_TRAZABLE_EXISTS}
            ) AS TotalOportunidades,
            (SELECT COUNT(*)
             FROM adm.Oportunidad o
             WHERE o.Origen = N'Linkedin'
               {_OPP_TRAZABLE_EXISTS}
               AND EXISTS (
                   SELECT 1 FROM adm.HistorialEstado he
                   WHERE he.IdOportunidad = o.Id
                     AND he.IdEstado = 3 AND he.IdOcurrencia = 6
               )
            ) AS TotalConvertidos
    """)
    with engine.connect() as conn:
        row = conn.execute(sql).fetchone()

    total = row[0]
    correctos = row[1]
    fallados = row[2]
    opps = row[3]
    convertidos = row[4]
    validados = correctos + fallados

    from config import UPDATE_INTERVAL_MINUTES
    return {
        "Total Leads": total,
        "Correctos": correctos,
        "Fallados": fallados,
        "Tasa Correccion": round(correctos / validados, 4) if validados else 0,
        "Oportunidades": opps,
        "Tasa Opp (s/correctos)": round(opps / correctos, 4) if correctos else 0,
        "Convertidos": convertidos,
        "Tasa Conversion": round(convertidos / opps, 4) if opps else 0,
        "Frecuencia de actualizacion": f"Cada {UPDATE_INTERVAL_MINUTES} minutos",
        "Ultima Actualizacion": datetime.now().strftime("%Y-%m-%d %H:%M"),
    }


# ── Costo por Estado ────────────────────────────────────────────────────────

def get_cost_per_state(engine, marketing_df: pd.DataFrame) -> pd.DataFrame:
    """Calcula costo por estado usando cascada de tasas secuenciales.

    Cada costo = costo del estado anterior / tasa de conversion al siguiente.
    Esto muestra explicitamente como cada tasa impacta el costo final.
    """
    raw = _get_raw_funnel(engine)

    merged = raw.merge(marketing_df, left_on="FormName", right_on="FormName", how="left")
    merged["TotalUSD"] = merged["TotalUSD"].fillna(0)

    validados = merged["_correctos"] + merged["_fallados"]
    usd = merged["TotalUSD"]
    leads = merged["_leads"]

    # Tasas secuenciales (nivel maximo)
    t_corr    = (merged["_correctos"] / validados).where(validados > 0, 0)
    t_opp     = (merged["_opp"] / merged["_correctos"]).where(merged["_correctos"] > 0, 0)
    t_reg_cal = (merged["_calificado"] / merged["_registrado"]).where(merged["_registrado"] > 0, 0)
    t_cal_pot = (merged["_potencial"] / merged["_calificado"]).where(merged["_calificado"] > 0, 0)
    t_pot_pro = (merged["_promesa"] / merged["_potencial"]).where(merged["_potencial"] > 0, 0)
    t_pro_cob = (merged["_cobranza"] / merged["_promesa"]).where(merged["_promesa"] > 0, 0)
    t_cob_con = (merged["_convertido"] / merged["_cobranza"]).where(merged["_cobranza"] > 0, 0)

    # Costos en cascada: cada uno = anterior / tasa
    def _cascade(prev_cost, tasa):
        return (prev_cost / tasa).round(2).where(tasa > 0, 0.0)

    cpl       = (usd / leads).round(2).where(leads > 0, 0.0)
    c_corr    = _cascade(cpl, t_corr)
    c_opp     = _cascade(c_corr, t_opp)
    c_cal     = _cascade(c_opp, t_reg_cal)
    c_pot     = _cascade(c_cal, t_cal_pot)
    c_pro     = _cascade(c_pot, t_pot_pro)
    c_cob     = _cascade(c_pro, t_pro_cob)
    c_conv    = _cascade(c_cob, t_cob_con)

    df = pd.DataFrame()
    df["Producto"] = merged["FormName"]
    df["USD Invertido"] = usd
    df["Costo x Lead"] = cpl
    df["Tasa Correccion"] = t_corr.round(4)
    df["Costo x Correcto"] = c_corr
    df["Tasa Opp"] = t_opp.round(4)
    df["Costo x Oportunidad"] = c_opp
    df["Tasa Reg->Cal"] = t_reg_cal.round(4)
    df["Costo x Calificado"] = c_cal
    df["Tasa Cal->Pot"] = t_cal_pot.round(4)
    df["Costo x Potencial"] = c_pot
    df["Tasa Pot->Pro"] = t_pot_pro.round(4)
    df["Costo x Promesa"] = c_pro
    df["Tasa Pro->Cob"] = t_pro_cob.round(4)
    df["Costo x Cobranza"] = c_cob
    df["Tasa Cob->Conv"] = t_cob_con.round(4)
    df["Costo x Venta"] = c_conv

    df = df.sort_values("USD Invertido", ascending=False)
    return df
