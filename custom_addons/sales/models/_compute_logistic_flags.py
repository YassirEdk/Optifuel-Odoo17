from odoo import models, fields, api
import json


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    logistic_parms = fields.Char('Paramètre Logistique', compute='_compute_logistic_parms', store=True)
    logistic_flex = fields.Boolean('Flexibilité', compute='_compute_logistic_flags', store=False)
    logistic_pompe = fields.Boolean('Préférence Pompe', compute='_compute_logistic_flags', store=False)

    @api.depends('partner_id.load_flexibility', 'partner_id.prefere_pompe')
    def _compute_logistic_flags(self):
        for order in self:
            order.logistic_flex = order.partner_id.load_flexibility
            order.logistic_pompe = order.partner_id.prefere_pompe

    @api.depends('partner_id.solo', 'partner_id.priver', 'partner_id.prefere_pompe', 'partner_id.load_flexibility','partner_id.grand_camion','partner_id.f_propre','partner_id.partner_latitude','partner_id.partner_longitude')
    def _compute_logistic_parms(self):
        for order in self:
            order.logistic_parms = json.dumps(order._get_logistic_data_from_partner())

    def _get_logistic_data_from_partner(self):
        self.ensure_one()
        partner = self.partner_id
        return {
            'solo': partner.solo,
            'grand_camion': partner.grand_camion,  
            'f_propre': partner.f_propre,
            'priver': partner.priver,
            'load_flexibility': partner.load_flexibility,
            'pref_pompe': partner.prefere_pompe,
            'partner_latitude': partner.partner_latitude,
            'partner_longitude': partner.partner_longitude,
        }

