"""Run with: python -m unittest discover tests -t ."""

import unittest
from email.message import EmailMessage
from unittest.mock import MagicMock, patch

from utils.parser import UNKNOWN_DETAIL, parse_body
from utils.retrieve_emails import _find_mailbox, parse_message, retrieve_expenses

HTML_PAYMENT = """<html><head><style>td {{ width: 10px }}</style></head><body>
<!-- TEXTO --><table><tr><td align="center">
  Ana, <br>
  te confirmamos que <strong>has pagado 12.00 EUR</strong> con tu tarjeta
  terminada en 1234 <strong>en {merchant}</strong>. <br><br>
  Consulta todos tus detalles y movimientos en tu <strong>Banca Online.</strong>
</td></tr></table></body></html>"""

HTML_HOLD = """<table><tr><td>Ana, <br>
te informamos de que <strong>Servicio.com ha realizado una retenci&oacute;n de 15.00 EUR
en tu tarjeta</strong> terminada en 1234. <br><br>
Para m&aacute;s informaci&oacute;n, entra en tu <strong>Banca Online.</strong></td></tr></table>"""

PAID = "Ana,\nte confirmamos que has pagado {} EUR con tu tarjeta terminada en 1234 en {}."
FOOTER = "\n\nConsulta todos tus detalles y movimientos en tu Banca Online."

CASES = [
    (PAID.format("10.00", "COMERCIO UNO") + FOOTER, "10.00", "COMERCIO UNO"),
    (PAID.format("20.50", "TIENDA.DOS") + FOOTER, "20.50", "TIENDA.DOS"),
    (PAID.format("30.25", "COMERCIO TRES"), "30.25", "COMERCIO TRES"),
    (PAID.format("10.00", "COMERCIO UNO") + FOOTER.replace("\n\n", " "), "10.00", "COMERCIO UNO"),
    (PAID.format("10.00", "COMERCIO\r\nUNO") + FOOTER.replace("\n", "\r\n"), "10.00", "COMERCIO UNO"),
    (
        "Ana,\nte informamos de que Servicio.com ha realizado una retención de 15.00 EUR "
        "en tu tarjeta terminada en 1234.\n\nPara más información, entra en tu Banca Online.",
        "15.00",
        "Servicio.com",
    ),
    (HTML_PAYMENT.format(merchant="COMERCIO CUATRO"), "12.00", "COMERCIO CUATRO"),
    (HTML_PAYMENT.format(merchant="UNO&amp;DOS"), "12.00", "UNO&DOS"),
    (HTML_HOLD, "15.00", "Servicio.com"),
    # Old formats
    (
        "Te escribimos para comunicarte el pago de 2.00 EUR con tu tarjeta acabada en 1234 "
        "en CAFETERIA UNO.",
        "2.00",
        "CAFETERIA UNO",
    ),
    (
        "Te escribimos para comunicarte que se ha efectuado una retención de 18.00 EUR por "
        "parte de BAR DOS con la tarjeta acabada en 1234.",
        "18.00",
        "BAR DOS",
    ),
    # Reworded sentence and other amount formats
    ("Has hecho una compra de 30,25 € con tu tarjeta 1234 en BAR SOL.", "30.25", "BAR SOL"),
    (PAID.format("1.234,56", "TIENDA TRES"), "1234.56", "TIENDA TRES"),
    (PAID.format("1,234.56", "TIENDA TRES"), "1234.56", "TIENDA TRES"),
]


class ParserTest(unittest.TestCase):
    def test_known_formats(self):
        for body, amount, detail in CASES:
            with self.subTest(body=body):
                parsed = parse_body("2025-01-02", body)
                self.assertEqual(
                    parsed, {"fecha": "2025-01-02", "importe": amount, "detalle": detail}
                )

    def test_unknown_merchant_is_kept(self):
        parsed = parse_body("2025-01-02", "Cargo de 9.99 EUR.")
        self.assertEqual((parsed["importe"], parsed["detalle"]), ("9.99", UNKNOWN_DETAIL))

    def test_no_amount(self):
        self.assertIsNone(parse_body("2025-01-02", "Hola"))
        self.assertIsNone(parse_body("2025-01-02", ""))

    def test_falls_back_to_html_part(self):
        msg = EmailMessage()
        msg["Date"] = "Thu, 02 Jan 2025 10:00:00 +0000"
        msg.set_content("Abre este correo en tu navegador")
        msg.add_alternative(HTML_HOLD, subtype="html")
        self.assertEqual(
            parse_message(msg),
            {"fecha": "2025-01-02", "importe": "15.00", "detalle": "Servicio.com"},
        )

    def test_expenses_are_sorted_by_date(self):
        # Mailbox order: the oldest email is the last one
        mailbox = {
            b"1": ("Fri, 03 Jan 2025 10:00:00 +0000", "TRES"),
            b"2": ("Thu, 02 Jan 2025 18:00:00 +0000", "DOS"),
            b"3": ("Thu, 02 Jan 2025 09:00:00 +0000", "UNO"),
        }

        def fetch(mail_id, _):
            msg = EmailMessage()
            msg["Date"], merchant = mailbox[mail_id]
            msg.set_content(PAID.format("10.00", merchant))
            return "OK", [(b"", msg.as_bytes())]

        imap = MagicMock()
        imap.list.return_value = (
            "OK",
            [b'(\\HasNoChildren) "/" "INBOX"', b'(\\All \\HasNoChildren) "/" "[Gmail]/Todos"'],
        )
        imap.select.return_value = ("OK", [b"3"])
        imap.search.return_value = ("OK", [b"1 2 3"])
        imap.fetch.side_effect = fetch
        with (
            patch("utils.retrieve_emails.establish_connection", return_value=imap),
            patch("utils.retrieve_emails.login", return_value=("OK", [])),
            patch("utils.retrieve_emails.logout"),
        ):
            expenses = retrieve_expenses("02-Jan-2025", "04-Jan-2025")
        self.assertEqual([e["detalle"] for e in expenses], ["UNO", "DOS", "TRES"])
        imap.select.assert_called_once_with('"[Gmail]/Todos"')

    def test_inbox_is_used_without_all_mail_folder(self):
        imap = MagicMock()
        imap.list.return_value = ("OK", [b'(\\HasNoChildren) "/" "INBOX"'])
        self.assertEqual(_find_mailbox(imap), "INBOX")


if __name__ == "__main__":
    unittest.main()
