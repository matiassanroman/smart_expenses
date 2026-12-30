"""
Main application entrypoint.

    python app.py                                          Yesterday (GitHub Actions)
    python app.py --desde 01/03/2026 --hasta 31/03/2026    Date range, both included
"""

import argparse
import logging
import os
import sys

from datetime import date, datetime, timedelta
from pathlib import Path

from utils.classifier import classify_expenses
from utils.retrieve_emails import retrieve_expenses
from utils.sheets import append_expenses

LOG_LEVEL = logging.INFO


def configure_logging():
    logging.basicConfig(
        level=LOG_LEVEL,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[logging.StreamHandler(sys.stdout)],
    )


def parse_day(value: str) -> date:
    try:
        return datetime.strptime(value, "%d/%m/%Y").date()
    except ValueError:
        raise argparse.ArgumentTypeError(f"fecha no válida: {value} (usa DD/MM/AAAA)")


def get_date_range(argv=None):
    """
    Return the first and last day to process, both included. Default: yesterday.
    """
    yesterday = date.today() - timedelta(days=1)
    parser = argparse.ArgumentParser(description="Guarda los gastos del correo en Google Sheets.")
    parser.add_argument("--desde", type=parse_day, help="primer día, DD/MM/AAAA")
    parser.add_argument("--hasta", type=parse_day, help="último día incluido, DD/MM/AAAA (por defecto, ayer)")
    args = parser.parse_args(argv)

    if args.hasta and not args.desde:
        parser.error("--hasta necesita también --desde")
    first_day = args.desde or yesterday
    last_day = args.hasta or yesterday
    if first_day > last_day:
        parser.error("--desde no puede ser posterior a --hasta")
    return first_day, last_day


def write_summary(first_day: date, last_day: date, expenses: list) -> None:
    """
    Write the number of expenses and the total to the SUMMARY_PATH file, if set.

    The workflow emails this file. The total must not be logged: the logs of a
    public repository are public.
    """
    path = os.getenv("SUMMARY_PATH")
    if not path:
        return
    total = sum(float(expense["importe"]) for expense in expenses)
    days = f"{first_day:%d/%m/%Y}"
    if last_day != first_day:
        days += f" - {last_day:%d/%m/%Y}"
    Path(path).write_text(
        f"Fecha: {days}\nGastos guardados: {len(expenses)}\nTotal: {total:.2f} EUR\n",
        encoding="utf-8",
    )


def main():
    first_day, last_day = get_date_range()
    configure_logging()
    logger = logging.getLogger(__name__)

    logger.info("Starting expense ingestion pipeline...")
    logger.info("Date range: %s to %s", first_day, last_day)
    since_date = first_day.strftime("%d-%b-%Y")
    # IMAP BEFORE excludes the given day
    next_date = (last_day + timedelta(days=1)).strftime("%d-%b-%Y")

    expenses = retrieve_expenses(since_date, next_date)
    
    if not expenses:
        logger.warning("No expenses retrieved.")
        write_summary(first_day, last_day, [])
        return
    
    classified = classify_expenses(expenses)
    append_expenses(classified)
    logger.info("Expenses saved: %s", len(classified))
    write_summary(first_day, last_day, classified)


if __name__ == "__main__":
    main()
