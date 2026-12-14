import logging
from datetime import datetime

import requests

from odoo import _, api, fields, models
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)

CBU_URL = "https://cbu.uz/uz/arkhiv-kursov-valyut/json/all/%s/"
CBU_TIMEOUT = 30


class ResCurrency(models.Model):
    _inherit = "res.currency"

    cbu_rate_uzs = fields.Float(
        string="CBU Rate (UZS)",
        compute="_compute_cbu_rate_uzs",
        digits=(12, 6),
        help="How many so'm one unit of this currency is worth (based on the latest stored rate).",
    )

    @api.depends("rate_ids.company_rate", "rate_ids.name")
    def _compute_cbu_rate_uzs(self):
        uzs = self.env.ref("base.UZS", raise_if_not_found=False)
        today = fields.Date.context_today(self)
        company = self.env.company

        def known(cur):
            # Odoo treats a currency without rates as 1.0, which would be misleading here.
            return cur == company.currency_id or any(
                not r.company_id or r.company_id == company for r in cur.rate_ids
            )

        for currency in self:
            if not uzs or currency == uzs:
                currency.cbu_rate_uzs = 1.0 if currency == uzs else 0.0
                continue
            if not (known(currency) and known(uzs)):
                currency.cbu_rate_uzs = 0.0
                continue
            currency.cbu_rate_uzs = currency._convert(1.0, uzs, company, today, round=False)

    # ------------------------------------------------------------------
    # CBU API
    # ------------------------------------------------------------------
    @api.model
    def _cbu_fetch_rates(self, date=None):
        """Return {ISO code: UZS per 1 unit} for the given date from cbu.uz.

        The returned dict always contains 'UZS': 1.0. The second value is the
        date CBU says the rates are valid for.
        """
        date = date or fields.Date.context_today(self)
        url = CBU_URL % fields.Date.to_string(date)
        try:
            response = requests.get(url, timeout=CBU_TIMEOUT)
            response.raise_for_status()
            payload = response.json()
        except (requests.RequestException, ValueError) as e:
            raise UserError(_("Could not reach the Central Bank (cbu.uz): %s", e)) from e

        if not isinstance(payload, list) or not payload:
            raise UserError(_("cbu.uz returned an empty or invalid response."))

        rates = {"UZS": 1.0}
        rate_date = None
        for item in payload:
            try:
                code = item["Ccy"].strip().upper()
                nominal = float(item.get("Nominal") or 1)
                rate = float(item["Rate"])
            except (KeyError, TypeError, ValueError):
                _logger.warning("CBU: noto'g'ri qator o'tkazib yuborildi: %s", item)
                continue
            if rate <= 0 or nominal <= 0:
                continue
            rates[code] = rate / nominal
            if not rate_date and item.get("Date"):
                try:
                    rate_date = datetime.strptime(item["Date"], "%d.%m.%Y").date()
                except ValueError:
                    pass
        return rates, rate_date or date

    @api.model
    def cbu_update_rates(self, date=None, companies=None):
        """Create or update res.currency.rate records from CBU.

        Works for any company currency: Odoo stores, per company, how many
        units of the currency equal 1 unit of the company currency, so
        rate(X) = UZS_per(company currency) / UZS_per(X).
        Returns the number of rate records written.
        """
        rates, rate_date = self._cbu_fetch_rates(date)
        companies = companies or self.env["res.company"].search([])
        Rate = self.env["res.currency.rate"].sudo()
        currencies = self.sudo().search([("active", "=", True)])
        written = 0
        for company in companies:
            company_code = company.currency_id.name
            if company_code not in rates:
                _logger.warning(
                    "CBU: no rate for the currency of company %s (%s)", company.name, company_code
                )
                continue
            base = rates[company_code]
            for currency in currencies:
                if currency == company.currency_id or currency.name not in rates:
                    continue
                value = base / rates[currency.name]
                existing = Rate.search(
                    [
                        ("currency_id", "=", currency.id),
                        ("company_id", "=", company.id),
                        ("name", "=", rate_date),
                    ],
                    limit=1,
                )
                if existing:
                    existing.rate = value
                else:
                    Rate.create(
                        {
                            "currency_id": currency.id,
                            "company_id": company.id,
                            "name": rate_date,
                            "rate": value,
                        }
                    )
                written += 1
        _logger.info("CBU: %s rates written for %s", written, rate_date)
        return written

    @api.model
    def _cron_cbu_update_rates(self):
        try:
            self.cbu_update_rates()
        except UserError as e:
            _logger.error("Could not update CBU rates: %s", e)
