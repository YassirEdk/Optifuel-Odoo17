from odoo import models, fields, api, _
import logging

_logger = logging.getLogger(__name__)

class StockVoyage(models.Model):
    _inherit = 'stock.voyage'

    kilometrage_total = fields.Float(string="Kilométrage Total", compute="_compute_kilometrage_total", store=True)

    @api.depends('picking_ids', 'depot_chargement_id')
    def _compute_kilometrage_total(self):
        for record in self:
            total_km = 0.0
            try:
                DistanceMatrix = self.env['distance.matrix']
                for picking in record.picking_ids:
                    if picking.partner_id and record.depot_chargement_id:
                        distance = DistanceMatrix.search([
                            ('destination_partner_id', '=', picking.partner_id.id),
                            ('origin_warehouse_id', '=', record.depot_chargement_id.id)
                        ], limit=1)
                        if distance:
                            total_km += distance.distance_km
            except Exception as e:
                _logger.error(f"[Voyage #{record.name}] Erreur lors du calcul du kilométrage : {e}")
            record.kilometrage_total = total_km
