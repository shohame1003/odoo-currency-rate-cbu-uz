from datetime import date
from unittest.mock import MagicMock, patch

import requests

from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged

FAKE_PAYLOAD = [
    {"Ccy": "USD", "Nominal": "1", "Rate": "12000.00", "Date": "10.12.2026"},
    {"Ccy": "EUR", "Nominal": "1", "Rate": "13000.00", "Date": "10.12.2026"},
    {"Ccy": "RUB", "Nominal": "1", "Rate": "150.00", "Date": "10.12.2026"},
    {"Ccy": "JPY", "Nominal": "10", "Rate": "800.00", "Date": "10.12.2026"},
]

PATCH_TARGET = "odoo.addons.currency_rate_cbu_uz.models.res_currency.requests.get"


def _fake_response(payload):
    resp = MagicMock()
    resp.json.return_value = payload
    resp.raise_for_status.return_value = None
    return resp


@tagged("post_install", "-at_install")
class TestCbuRates(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.uzs = cls.env.ref("base.UZS")
        cls.usd = cls.env.ref("base.USD")
        cls.eur = cls.env.ref("base.EUR")
        cls.jpy = cls.env.ref("base.JPY")
        (cls.uzs | cls.usd | cls.eur | cls.jpy).active = True
        cls.company_uzs = cls.env["res.company"].create(
            {"name": "UZS Company", "currency_id": cls.uzs.id}
        )
        cls.company_usd = cls.env["res.company"].create(
            {"name": "USD Company", "currency_id": cls.usd.id}
        )
        cls.day = date(2026, 12, 10)

    def _rate(self, currency, company):
        return self.env["res.currency.rate"].search(
            [("currency_id", "=", currency.id), ("company_id", "=", company.id), ("name", "=", self.day)]
        )

    def test_fetch_parses_nominal(self):
        with patch(PATCH_TARGET, return_value=_fake_response(FAKE_PAYLOAD)) as get:
            rates, rate_date = self.env["res.currency"]._cbu_fetch_rates(self.day)
        self.assertIn("2026-12-10", get.call_args[0][0])
        self.assertEqual(rate_date, self.day)
        self.assertEqual(rates["UZS"], 1.0)
        self.assertAlmostEqual(rates["USD"], 12000.0)
        self.assertAlmostEqual(rates["JPY"], 80.0)  # 800 / 10 nominal

    def test_update_for_uzs_company(self):
        with patch(PATCH_TARGET, return_value=_fake_response(FAKE_PAYLOAD)):
            self.env["res.currency"].cbu_update_rates(self.day, self.company_uzs)
        usd_rate = self._rate(self.usd, self.company_uzs)
        self.assertEqual(len(usd_rate), 1)
        self.assertAlmostEqual(usd_rate.rate, 1 / 12000.0, places=12)
        # 100 USD -> UZS
        amount = self.usd._convert(100, self.uzs, self.company_uzs, self.day)
        self.assertAlmostEqual(amount, 1200000.0, places=2)
        amount = self.jpy._convert(1000, self.uzs, self.company_uzs, self.day)
        self.assertAlmostEqual(amount, 80000.0, places=2)

    def test_update_for_usd_company(self):
        with patch(PATCH_TARGET, return_value=_fake_response(FAKE_PAYLOAD)):
            self.env["res.currency"].cbu_update_rates(self.day, self.company_usd)
        self.assertAlmostEqual(self._rate(self.uzs, self.company_usd).rate, 12000.0)
        self.assertAlmostEqual(self._rate(self.eur, self.company_usd).rate, 12000.0 / 13000.0)
        self.assertFalse(self._rate(self.usd, self.company_usd))

    def test_update_is_idempotent(self):
        with patch(PATCH_TARGET, return_value=_fake_response(FAKE_PAYLOAD)):
            self.env["res.currency"].cbu_update_rates(self.day, self.company_uzs)
        changed = [dict(row, Rate="12500.00") if row["Ccy"] == "USD" else row for row in FAKE_PAYLOAD]
        with patch(PATCH_TARGET, return_value=_fake_response(changed)):
            self.env["res.currency"].cbu_update_rates(self.day, self.company_uzs)
        usd_rate = self._rate(self.usd, self.company_uzs)
        self.assertEqual(len(usd_rate), 1)
        self.assertAlmostEqual(usd_rate.rate, 1 / 12500.0, places=12)

    def test_network_error_raises_user_error(self):
        with patch(PATCH_TARGET, side_effect=requests.ConnectionError("offline")):
            with self.assertRaises(UserError):
                self.env["res.currency"].cbu_update_rates(self.day, self.company_uzs)

    def test_cron_swallows_errors(self):
        with patch(PATCH_TARGET, side_effect=requests.Timeout("timeout")):
            self.env["res.currency"]._cron_cbu_update_rates()

    def test_cbu_rate_uzs_display(self):
        gbp = self.env.ref("base.GBP")
        gbp.rate_ids.unlink()
        with patch(PATCH_TARGET, return_value=_fake_response(FAKE_PAYLOAD)):
            self.env["res.currency"].cbu_update_rates(self.day, self.company_uzs)
        env = self.env(context=dict(self.env.context, allowed_company_ids=self.company_uzs.ids))
        usd = env["res.currency"].browse(self.usd.id).with_context(date=self.day)
        self.assertGreater(usd.cbu_rate_uzs, 0.0)
        # GBP has no rate at all: must not pretend to be 1 UZS.
        self.assertEqual(env["res.currency"].browse(gbp.id).cbu_rate_uzs, 0.0)
        self.assertEqual(env["res.currency"].browse(self.uzs.id).cbu_rate_uzs, 1.0)

    def test_wizard(self):
        wizard = self.env["cbu.rate.wizard"].create(
            {"date": self.day, "company_ids": [(6, 0, self.company_uzs.ids)]}
        )
        with patch(PATCH_TARGET, return_value=_fake_response(FAKE_PAYLOAD)):
            action = wizard.action_update()
        self.assertEqual(action["tag"], "display_notification")
        self.assertTrue(self._rate(self.eur, self.company_uzs))
