from odoo import models, fields, api
import json 

class SaleOrder(models.Model):
    _inherit = 'sale.order'

    logistic_parms = fields.Char('Paramètre Logistique', compute='_compute_logistic_parms', store=True)

    # Add helper fields for display
    logistic_flex = fields.Boolean('Flexibilité', compute='_compute_logistic_flags', store=False)
    logistic_pompe = fields.Boolean('Préférence Pompe', compute='_compute_logistic_flags', store=False)

    @api.depends('partner_id.solo', 'partner_id.priver', 'partner_id.prefere_pompe', 'partner_id.load_flexibility')
    def _compute_logistic_parms(self):
        for order in self:
            order.logistic_parms = json.dumps(order._get_logistic_data_from_partner())

    def _get_logistic_data_from_partner(self):
        self.ensure_one()
        partner = self.partner_id
        return {
            'solo': partner.solo,
            #'priver': partner.grand_camion,
            'load_flexibility': partner.load_flexibility,
            'pref_pompe': partner.prefere_pompe,
        }
    product_lines_json = fields.Text(
       string="Produits (JSON)",
       compute="_compute_product_lines_json",
       store=False,
    )

    