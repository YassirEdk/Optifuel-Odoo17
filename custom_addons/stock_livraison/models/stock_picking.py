from odoo import models, fields

    
class StockPicking(models.Model):
    _inherit = 'stock.picking'

    camion_name = fields.Char(string="Camion")
    voyage_id = fields.Many2one('stock.voyage', string="Voyage") 