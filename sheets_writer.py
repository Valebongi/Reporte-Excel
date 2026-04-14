import logging
from datetime import date, datetime
from decimal import Decimal

import gspread
import pandas as pd
from google.oauth2.service_account import Credentials

from config import GOOGLE_CREDS_FILE, GOOGLE_SHEETS_ID, MARKETING_SHEET_ID, MARKETING_TAB_NAME

logger = logging.getLogger(__name__)

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive.file",
]

# ── Paleta (basada en el reporte de marketing) ───────────────────────────────
_HEADER_BG     = {"red": 0.20, "green": 0.24, "blue": 0.35}   # azul oscuro elegante
_HEADER_FG     = {"red": 1.0,  "green": 1.0,  "blue": 1.0}
_SUBHEADER_BG  = {"red": 0.851, "green": 0.882, "blue": 0.949}  # azul grisaceo (del mkt sheet)
_ROW_EVEN_BG   = {"red": 1.0,  "green": 1.0,  "blue": 1.0}      # blanco
_ROW_ODD_BG    = {"red": 1.0,  "green": 1.0,  "blue": 1.0}      # blanco
_CELESTE_BG    = {"red": 0.87, "green": 0.92, "blue": 0.97}     # celeste claro
_WHITE_BG      = {"red": 1.0,  "green": 1.0,  "blue": 1.0}     # blanco
_KPI_LABEL_BG  = {"red": 0.20, "green": 0.24, "blue": 0.35}
_KPI_VALUE_BG  = {"red": 0.945, "green": 0.953, "blue": 0.973}
_KPI_RATE_BG   = {"red": 0.878, "green": 0.933, "blue": 0.878}
_SEPARATOR_BG  = {"red": 0.82, "green": 0.84, "blue": 0.86}     # gris claro para separadores
_TITLE_BG      = {"red": 0.13, "green": 0.16, "blue": 0.25}     # azul muy oscuro para titulo


def get_client() -> gspread.Client:
    creds = Credentials.from_service_account_file(GOOGLE_CREDS_FILE, scopes=SCOPES)
    return gspread.authorize(creds)


def _sanitize(val):
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return ""
    if isinstance(val, Decimal):
        return float(val)
    if isinstance(val, (datetime, date)):
        return val.isoformat()
    return val


def _get_or_create_ws(sheet, tab_name, rows, cols):
    try:
        ws = sheet.worksheet(tab_name)
    except gspread.WorksheetNotFound:
        ws = sheet.add_worksheet(title=tab_name, rows=rows, cols=cols)
    return ws


def _col_letter(idx):
    result = ""
    idx += 1
    while idx > 0:
        idx, rem = divmod(idx - 1, 26)
        result = chr(65 + rem) + result
    return result


def _classify_columns(columns):
    """Clasifica columnas en: normal, tasa, costo."""
    types = []
    for c in columns:
        c_upper = str(c).upper()
        if "TASA" in c_upper or c_upper.startswith("%"):
            types.append("rate")
        elif "COSTO" in c_upper or "USD" in c_upper:
            types.append("cost")
        else:
            types.append("normal")
    return types


_BLACK = {"red": 0, "green": 0, "blue": 0}
_BORDER_SOLID = {"style": "SOLID", "colorStyle": {"rgbColor": _BLACK}}
_BORDER_MEDIUM = {"style": "SOLID_MEDIUM", "colorStyle": {"rgbColor": _BLACK}}
_ALL_BORDERS = {"top": _BORDER_SOLID, "bottom": _BORDER_SOLID, "left": _BORDER_SOLID, "right": _BORDER_SOLID}
_COST_HIGHLIGHT_BG = {"red": 0.10, "green": 0.27, "blue": 0.60}  # azul fuerte para USD invertido y costo x venta


def _apply_full_format(ws, df, total_sheet_rows, ncols, spaced):
    """Aplica formato con bordes negros, colores fuertes, producto en bold."""
    col_types = _classify_columns(df.columns)
    batch_fmt = []

    # ── Header: todos azul oscuro con texto blanco, doble alto ──
    for j in range(ncols):
        col_l = _col_letter(j)
        batch_fmt.append({
            "range": f"{col_l}2",
            "format": {
                "backgroundColor": _HEADER_BG,
                "textFormat": {"bold": True, "fontSize": 10, "foregroundColorStyle": {"rgbColor": _HEADER_FG}},
                "horizontalAlignment": "CENTER",
                "verticalAlignment": "MIDDLE",
                "wrapStrategy": "WRAP",
                "borders": _ALL_BORDERS,
            },
        })

    # ── Filas de datos ──
    data_row_idx = 0
    for i in range(total_sheet_rows):
        sheet_row = i + 3  # +3 porque fila 1=titulo, fila 2=header
        is_empty_spacer = spaced and (i % 2 == 1)

        if is_empty_spacer:
            end_col = _col_letter(ncols - 1)
            batch_fmt.append({
                "range": f"A{sheet_row}:{end_col}{sheet_row}",
                "format": {"backgroundColor": _SEPARATOR_BG},
            })
            continue
        else:
            bg_base = _ROW_EVEN_BG if data_row_idx % 2 == 0 else _ROW_ODD_BG
            data_row_idx += 1

            for j in range(ncols):
                col_l = _col_letter(j)
                col_name = str(df.columns[j]).upper() if j < len(df.columns) else ""
                is_first_col = j == 0
                is_cost_venta = "VENTA" in col_name
                is_usd_invertido = "USD INVERTIDO" in col_name

                if is_cost_venta or is_usd_invertido:
                    bg = _COST_HIGHLIGHT_BG
                    fg_color = _HEADER_FG
                    num_fmt = {"type": "NUMBER", "pattern": "$#,##0.00"}
                    bold = True
                elif col_types[j] == "rate":
                    bg = _CELESTE_BG
                    fg_color = _BLACK
                    num_fmt = {"type": "NUMBER", "pattern": "0.0000"}
                    bold = False
                elif col_types[j] == "cost":
                    bg = _WHITE_BG
                    fg_color = _BLACK
                    num_fmt = {"type": "NUMBER", "pattern": "$#,##0.00"}
                    bold = False
                else:
                    # Alternar celeste/blanco para columnas normales
                    bg = _CELESTE_BG if j % 2 == 1 else _WHITE_BG
                    fg_color = _BLACK
                    num_fmt = None
                    bold = is_first_col

                fmt_obj = {
                    "backgroundColor": bg,
                    "textFormat": {"bold": bold, "foregroundColorStyle": {"rgbColor": fg_color}},
                    "horizontalAlignment": "LEFT" if is_first_col else "CENTER",
                    "borders": _ALL_BORDERS,
                }
                if num_fmt:
                    fmt_obj["numberFormat"] = num_fmt

                batch_fmt.append({"range": f"{col_l}{sheet_row}", "format": fmt_obj})

    if batch_fmt:
        chunk = 500
        for i in range(0, len(batch_fmt), chunk):
            ws.batch_format(batch_fmt[i:i+chunk])


def _freeze_filter_resize(ws, total_sheet_rows, ncols):
    """Congela titulo+header, agrega filtros, ajusta anchos."""
    ws.freeze(rows=2)

    requests = [
        {"clearBasicFilter": {"sheetId": ws.id}},
        {"setBasicFilter": {"filter": {"range": {
            "sheetId": ws.id,
            "startRowIndex": 1, "endRowIndex": total_sheet_rows + 2,
            "startColumnIndex": 0, "endColumnIndex": ncols,
        }}}},
        # Titulo alto (fila 1)
        {"updateDimensionProperties": {
            "range": {"sheetId": ws.id, "dimension": "ROWS", "startIndex": 0, "endIndex": 1},
            "properties": {"pixelSize": 50}, "fields": "pixelSize",
        }},
        # Header doble de alto (fila 2)
        {"updateDimensionProperties": {
            "range": {"sheetId": ws.id, "dimension": "ROWS", "startIndex": 1, "endIndex": 2},
            "properties": {"pixelSize": 42}, "fields": "pixelSize",
        }},
        # Primera columna mas ancha
        {"updateDimensionProperties": {
            "range": {"sheetId": ws.id, "dimension": "COLUMNS", "startIndex": 0, "endIndex": 1},
            "properties": {"pixelSize": 230}, "fields": "pixelSize",
        }},
    ]
    # Columnas de datos
    if ncols > 1:
        requests.append({"updateDimensionProperties": {
            "range": {"sheetId": ws.id, "dimension": "COLUMNS", "startIndex": 1, "endIndex": ncols},
            "properties": {"pixelSize": 140}, "fields": "pixelSize",
        }})
    ws.spreadsheet.batch_update({"requests": requests})


# ── Writers publicos ─────────────────────────────────────────────────────────

def write_dataframe(client: gspread.Client, tab_name: str, df: pd.DataFrame,
                    spaced: bool = False):
    sheet = client.open_by_key(GOOGLE_SHEETS_ID)
    ncols = len(df.columns)

    if spaced:
        spaced_rows = []
        for _, row in df.iterrows():
            spaced_rows.append([_sanitize(v) for v in row.values])
            spaced_rows.append([""] * ncols)
        if spaced_rows:
            spaced_rows.pop()
        total_rows = len(spaced_rows)
    else:
        spaced_rows = [[_sanitize(v) for v in row] for row in df.values.tolist()]
        total_rows = len(spaced_rows)

    needed_rows = total_rows + 10
    ws = _get_or_create_ws(sheet, tab_name, needed_rows, ncols + 2)
    if ws.row_count < needed_rows:
        ws.resize(rows=needed_rows, cols=ncols + 2)
    ws.clear()

    # Fila 1: Titulo
    end_col = _col_letter(ncols - 1)
    ws.update("A1", [["Analisis de TC-Leads"]], value_input_option="USER_ENTERED")
    ws.merge_cells(f"A1:{end_col}1")
    ws.format("A1", {
        "backgroundColor": _TITLE_BG,
        "textFormat": {"bold": True, "fontSize": 14, "foregroundColorStyle": {"rgbColor": _HEADER_FG}},
        "horizontalAlignment": "CENTER",
        "verticalAlignment": "MIDDLE",
        "borders": _ALL_BORDERS,
    })

    # Fila 2: Header, Fila 3+: Datos
    header = df.columns.tolist()
    ws.update("A2", [header] + spaced_rows, value_input_option="USER_ENTERED")

    _apply_full_format(ws, df, total_rows, ncols, spaced)
    _freeze_filter_resize(ws, total_rows, ncols)

    logger.info("Tab '%s': %d filas con formato.", tab_name, len(df))


def write_summary(client: gspread.Client, summary: dict):
    sheet = client.open_by_key(GOOGLE_SHEETS_ID)
    ws = _get_or_create_ws(sheet, "Resumen", 20, 3)
    ws.clear()

    # Titulo
    ws.update("A1", [["OLYMPUS ANALYTICS"]], value_input_option="USER_ENTERED")
    ws.format("A1:B1", {
        "backgroundColor": _TITLE_BG,
        "textFormat": {"bold": True, "fontSize": 14, "foregroundColorStyle": {"rgbColor": _HEADER_FG}},
    })
    ws.merge_cells("A1:B1")

    # Subtitulo
    ws.update("A2", [["Resumen General"]], value_input_option="USER_ENTERED")
    ws.format("A2:B2", {
        "backgroundColor": _SUBHEADER_BG,
        "textFormat": {"bold": True, "fontSize": 11},
    })
    ws.merge_cells("A2:B2")

    # KPIs
    row = 4
    batch_data = []
    batch_fmt = []
    for key, val in summary.items():
        batch_data.append([key, _sanitize(val)])
        is_rate = "Tasa" in key
        batch_fmt.append({
            "range": f"A{row}",
            "format": {
                "backgroundColor": _KPI_LABEL_BG,
                "textFormat": {"bold": True, "fontSize": 10, "foregroundColorStyle": {"rgbColor": _HEADER_FG}},
                "horizontalAlignment": "LEFT",
                "borders": {"bottom": {"style": "SOLID", "colorStyle": {"rgbColor": _SEPARATOR_BG}}},
            },
        })
        batch_fmt.append({
            "range": f"B{row}",
            "format": {
                "backgroundColor": _KPI_RATE_BG if is_rate else _KPI_VALUE_BG,
                "textFormat": {"bold": True, "fontSize": 12},
                "horizontalAlignment": "CENTER",
                "numberFormat": {"type": "NUMBER", "pattern": "0.0000"} if is_rate else {},
                "borders": {"bottom": {"style": "SOLID", "colorStyle": {"rgbColor": _SEPARATOR_BG}}},
            },
        })
        row += 1

    ws.update(f"A4:B{3 + len(batch_data)}", batch_data, value_input_option="USER_ENTERED")
    ws.batch_format(batch_fmt)

    requests = [
        {"updateDimensionProperties": {
            "range": {"sheetId": ws.id, "dimension": "COLUMNS", "startIndex": 0, "endIndex": 1},
            "properties": {"pixelSize": 260}, "fields": "pixelSize",
        }},
        {"updateDimensionProperties": {
            "range": {"sheetId": ws.id, "dimension": "COLUMNS", "startIndex": 1, "endIndex": 2},
            "properties": {"pixelSize": 180}, "fields": "pixelSize",
        }},
    ]
    ws.spreadsheet.batch_update({"requests": requests})
    logger.info("Tab 'Resumen' actualizada.")


# ── Lector de marketing ──────────────────────────────────────────────────────

_WEEK_USD_COLS = [23, 26, 29, 32, 35, 38, 41, 44, 47, 50, 53, 56]
_SKIP_PREFIXES = ("META", "AVENCE", "< 50", "> 12", "> 15", "COMPLIM")


def _parse_decimal(val: str) -> float:
    val = val.strip()
    if not val or val == "-":
        return 0.0
    val = val.replace(".", "").replace(",", ".")
    try:
        return float(val)
    except ValueError:
        return 0.0


def read_marketing_spend(client: gspread.Client) -> pd.DataFrame:
    sheet = client.open_by_key(MARKETING_SHEET_ID)
    ws = sheet.worksheet(MARKETING_TAB_NAME)
    rows = ws.get_all_values()

    results = []
    for row in rows[5:]:
        programa = row[1].strip() if len(row) > 1 else ""
        if not programa or programa.upper().startswith(_SKIP_PREFIXES):
            continue

        total_usd = 0.0
        for col in _WEEK_USD_COLS:
            if col < len(row):
                total_usd += _parse_decimal(row[col])

        if total_usd > 0 or programa:
            results.append({"FormName": programa, "TotalUSD": round(total_usd, 2)})

    df = pd.DataFrame(results)
    if not df.empty:
        df = df.groupby("FormName", as_index=False)["TotalUSD"].sum()
    logger.info("Marketing: %d programas, USD total: %.2f",
                len(df), df["TotalUSD"].sum() if not df.empty else 0)
    return df
