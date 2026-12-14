{
    "name": "Uzbekistan Central Bank Exchange Rates (CBU)",
    "summary": "Load official exchange rates from cbu.uz automatically",
    "version": "17.0.1.0.0",
    "category": "Accounting/Accounting",
    "license": "LGPL-3",
    "author": "Shohjahon Shomurotov",
    "website": "https://github.com/shohame1003/odoo-currency-rate-cbu-uz",
    "depends": ["base"],
    "data": [
        "security/ir.model.access.csv",
        "data/ir_cron.xml",
        "wizard/cbu_rate_wizard_views.xml",
        "views/res_currency_views.xml",
    ],
    "installable": True,
    "application": False,
}
