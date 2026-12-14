# Uzbekistan Central Bank Exchange Rates for Odoo 17

An Odoo 17 module that loads the official daily exchange rates of the
Central Bank of the Republic of Uzbekistan ([cbu.uz](https://cbu.uz)) into
Odoo, so invoices, payments and reports in foreign currencies use the same
rates as the accountant's official books.

![Currency list with the CBU rate column](docs/01-currency-list-cbu-column.jpg)

## What it does

- **Daily automatic update:** a scheduled action fetches the rates once a day
  for every active currency in every company.
- **Manual load:** an administrator can load rates at any time from
  *Settings → Exchange Rates (CBU) → Load Rates* or from the button on
  a currency form.
- **Rate in so'm at a glance:** the currency list gets a "CBU Rate (UZS)"
  column that shows how many so'm one unit of each currency is worth.
- **Any company currency:** works whether the company currency is UZS, USD or
  anything else CBU publishes. Odoo stores rates relative to the company
  currency, and the module converts them correctly.
- **Correct units:** some currencies are quoted per 10 or 100 units on cbu.uz
  (for example JPY); the module divides by the nominal.
- **Safe to re-run:** loading the same day twice updates the existing rate
  instead of creating duplicates.
- **Rates are stored under the date that CBU reports for them.**

![Manual load window](docs/02-load-rates-wizard.jpg)

## Installation

1. Copy the `currency_rate_cbu_uz` folder into your Odoo 17 addons path.
2. Make sure the `requests` Python package is available (it ships with Odoo).
3. Update the apps list and install
   **"Uzbekistan Central Bank Exchange Rates (CBU)"**.
4. Activate the currencies you use (USD, EUR, RUB and so on).

The interface labels are in English, and Odoo translations can be added for Uzbek or Russian.

## Tests

The module has 8 automated tests. They replace the cbu.uz response with
sample data, so they run without internet access.

```bash
./odoo-bin -c odoo.conf -d test_db -u currency_rate_cbu_uz \
  --test-tags /currency_rate_cbu_uz --stop-after-init
```

The tests cover the nominal handling, UZS and USD companies, repeated loads,
network errors, the daily job, the so'm column and the manual load window.

## Technical notes

- Model changes: `res.currency` (new computed field `cbu_rate_uzs`, methods
  `cbu_update_rates` and `_cron_cbu_update_rates`) and a new wizard
  `cbu.rate.wizard`.
- Data source: `https://cbu.uz/uz/arkhiv-kursov-valyut/json/all/<date>/`.
- Depends only on `base`.

## License

LGPL-3. Author: Shohjahon Shomurotov.

I set up and customise Odoo for businesses (Sales, Inventory, POS,
Accounting, Manufacturing). Contact me through my Upwork profile.
