import logging
import sys

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.interval import IntervalTrigger

from config import UPDATE_INTERVAL_MINUTES, GOOGLE_SHEETS_ID
from db import (
    get_engine,
    get_funnel_sobre_total,
    get_funnel_secuencial,
    get_states_by_product,
    get_funnel_by_campaign,
    get_daily_trend,
    get_summary,
    get_cost_per_state,
)
from sheets_writer import get_client, write_dataframe, write_summary, read_marketing_spend

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)

TABS = [
    ("Embudo sobre Total",   get_funnel_sobre_total,  True),
    ("Embudo Secuencial",    get_funnel_secuencial,   True),
    ("Estados Actuales",     get_states_by_product,   False),
    ("Embudo por Campana",   get_funnel_by_campaign,  False),
    ("Tendencia Diaria",     get_daily_trend,         False),
]


def update_cycle():
    logger.info("=== Inicio ciclo de actualizacion ===")

    try:
        engine = get_engine()
    except Exception as e:
        logger.error("Error conectando a BD: %s", e)
        return

    sheets_ok = bool(GOOGLE_SHEETS_ID)
    client = None
    if sheets_ok:
        try:
            client = get_client()
        except Exception as e:
            logger.warning("Google Sheets no disponible: %s. Solo consola.", e)
            sheets_ok = False

    # Resumen global
    try:
        summary = get_summary(engine)
        logger.info("Resumen: %s", summary)
        if sheets_ok:
            write_summary(client, summary)
    except Exception as e:
        logger.error("Error en Resumen: %s", e)

    # Tabs con DataFrames
    for tab_name, query_fn, spaced in TABS:
        try:
            df = query_fn(engine)
            logger.info("Tab '%s': %d filas.", tab_name, len(df))
            if sheets_ok:
                write_dataframe(client, tab_name, df, spaced=spaced)
        except Exception as e:
            logger.error("Error en tab '%s': %s", tab_name, e)

    # Costo por Estado (requiere leer Sheet de marketing)
    if sheets_ok:
        try:
            marketing_df = read_marketing_spend(client)
            df_cost = get_cost_per_state(engine, marketing_df)
            logger.info("Tab 'Costo por Estado': %d filas.", len(df_cost))
            write_dataframe(client, "Costo por Estado", df_cost, spaced=True)
        except Exception as e:
            logger.error("Error en Costo por Estado: %s", e)

    logger.info("=== Ciclo completado ===\n")


def main():
    logger.info("Analytics module iniciado. Intervalo: %d min.", UPDATE_INTERVAL_MINUTES)

    if not GOOGLE_SHEETS_ID:
        logger.warning("GOOGLE_SHEETS_ID no configurado.")

    update_cycle()

    scheduler = BlockingScheduler()
    scheduler.add_job(
        update_cycle,
        IntervalTrigger(minutes=UPDATE_INTERVAL_MINUTES),
        id="analytics_update",
        max_instances=1,
    )
    logger.info("Scheduler activo. Ctrl+C para detener.")
    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        logger.info("Analytics module detenido.")


if __name__ == "__main__":
    main()
