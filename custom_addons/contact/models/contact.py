from odoo import fields, models

class CustomContact(models.Model):
    _inherit = 'res.partner'
    
    partner_latitude = fields.Float("Latitude")
    partner_longitude = fields.Float("Longitude")
    stock_capacity_max = fields.Float(string="Capacité Max de Stock")
    stock_critical_level = fields.Float(string="Niveau Critique de Stock")
    type_de_transport = fields.Selection([
        ('flotte_propre', 'Flotte_propre'),
        ('transport_privée', 'Transport_privée'),
    ], string="Type de Transport")
    prefere_pompe = fields.Boolean(string="Préférence Pompe")
    solo = fields.Boolean(string="Solo")
    grand_camion  = fields.Boolean(string="Grand Camion") #  pour les g camions 
    f_propre = fields.Boolean(string="Flotte Propre") # pour les propre
    priver = fields.Boolean(string="Privé")
    load_flexibility = fields.Boolean(string="Fléxibilité tonnage")
    role = fields.Selection([
        ('station_service', 'Station Service'),
        ('admin', 'Admin'),
        ('logistics', 'Logistics'),
        ('driver', 'Driver')
    ], string='Role', default='station_service')
    group_ids = fields.Many2many('res.groups', string="User Groups")
    
    # Nouveau champ pour stock actuel
    stock_current = fields.Float(string="Stock Actuel", compute="_compute_stock_current", store=True)

    def _compute_stock_current(self):
        for partner in self:
            # Ici, ajoute la logique pour récupérer le stock actuel du partenaire
            partner.stock_current = 1.0  # Remplace 0.0 par la vraie valeur du stock