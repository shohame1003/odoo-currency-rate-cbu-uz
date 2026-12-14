from odoo import _, fields, models


class CbuRateWizard(models.TransientModel):
    _name = "cbu.rate.wizard"
    _description = "Load Central Bank exchange rates"

    date = fields.Date(string="Date", required=True, default=fields.Date.context_today)
    company_ids = fields.Many2many(
        "res.company",
        string="Companies",
        default=lambda self: self.env.companies,
        required=True,
    )

    def action_update(self):
        self.ensure_one()
        count = self.env["res.currency"].cbu_update_rates(self.date, self.company_ids)
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("Central Bank Exchange Rates"),
                "message": _("%s exchange rates updated.", count),
                "type": "success",
                "sticky": False,
                "next": {"type": "ir.actions.act_window_close"},
            },
        }
