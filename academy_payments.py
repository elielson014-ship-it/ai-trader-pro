"""Manual checkout communication helpers. No payments or customer access changes."""
from decimal import Decimal, ROUND_HALF_UP
from urllib.parse import urlsplit
import re

PRICE = Decimal("29.90")
PRODUCT = "V.E.R.A IA Academy — acesso educacional por 30 dias"
DESCRIPTION = ("Laboratório de velas fictícias, estudo de indicadores e importação de histórico autorizado. "
               "Sem sinais de operações ao vivo, apostas, conexão com corretoras ou promessa de rendimento. "
               "Acesso de 30 dias após confirmação e liberação manual; sem renovação automática.")
APP_URL = "https://ai-trader-pro-ak7hgpgewsmcucmxawqdrj.streamlit.app/"


def valid_payment_link(value):
    """Accept only expected public Mercado Pago short-link shape; not ownership verification."""
    if not isinstance(value, str):
        return False
    value = value.strip()
    try:
        parsed = urlsplit(value)
        return (parsed.scheme == "https" and parsed.netloc in ("mpago.la", "mpago.br")
                and re.fullmatch(r"/[A-Za-z0-9_-]+/?", parsed.path) is not None
                and not parsed.query and not parsed.fragment)
    except ValueError:
        return False


def payment_message(link):
    if not valid_payment_link(link):
        raise ValueError("Use o link curto de cobrança gerado pela sua conta Mercado Pago.")
    return (f"V.E.R.A IA Academy — R$ 29,90 por 30 dias de acesso. Sem renovação automática.\n"
            f"{DESCRIPTION}\n"
            f"Pagamento pelo Mercado Pago: {link.strip()}\n"
            f"Cadastre-se em {APP_URL} e informe ao suporte o e-mail de cadastro, "
            "para vincular a cobrança. A liberação acontece após a confirmação do pagamento pelo administrador.")


def estimated_receipt(quantity, rate_pct):
    """Illustrative gross/fee/net; accounting and individual transaction fees may differ."""
    if type(quantity) is not int or not 1 <= quantity <= 10000:
        raise ValueError("Quantidade inválida.")
    rate = Decimal(str(rate_pct))
    if not rate.is_finite() or not Decimal("0") <= rate <= Decimal("100"):
        raise ValueError("Taxa inválida.")
    per_sale_fee = (PRICE * rate / 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    gross = PRICE * quantity
    fees = per_sale_fee * quantity
    return gross, fees, gross - fees
