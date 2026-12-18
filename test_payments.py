import unittest
from decimal import Decimal
from academy_payments import valid_payment_link, payment_message, estimated_receipt

class PaymentsTests(unittest.TestCase):
    def test_links(self):
        self.assertTrue(valid_payment_link("https://mpago.la/Example123"))
        self.assertTrue(valid_payment_link("https://mpago.br/Example123"))
        for value in ["https://mpago.la.evil.example/aaa","https://mpago.la@evil.example/aaa",
                      "http://mpago.la/aaa","https://mpago.la:444/aaa",
                      "https://mpago.la/","https://mpago.la/aaa?x=foo",
                      "https://mpago.la/aaa#x","javascript:alert(1)",None]:
            self.assertFalse(valid_payment_link(value),value)
            with self.assertRaises(ValueError): payment_message(value)
    def test_message(self):
        msg=payment_message("https://mpago.la/Example123")
        self.assertIn("R$ 29,90",msg)
        self.assertIn("30 dias",msg)
        self.assertIn("Sem renovação automática",msg)
        self.assertIn("confirmação do pagamento",msg)
    def test_estimate(self):
        self.assertEqual(estimated_receipt(10,0.99),(Decimal("299.00"),Decimal("3.00"),Decimal("296.00")))
        self.assertEqual(estimated_receipt(1,0),(Decimal("29.90"),Decimal("0.00"),Decimal("29.90")))
        for q,r in [(0,5),(10,-1),(10,101),(10,"nan")]:
            with self.assertRaises(ValueError): estimated_receipt(q,r)
