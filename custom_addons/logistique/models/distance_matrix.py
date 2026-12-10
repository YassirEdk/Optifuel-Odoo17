from odoo import models, fields, api
from odoo.exceptions import UserError
import requests
import logging

_logger = logging.getLogger(__name__)

# Clé API GraphHopper : un paramètre système, jamais dans le code
# (Paramètres > Technique > Paramètres système, en mode développeur).
GRAPHHOPPER_KEY_PARAM = 'logistique.graphhopper_api_key'

class DistanceMatrix(models.Model):
    _name = 'distance.matrix'
    _description = 'Matrice de distances GraphHopper'

    origin_warehouse_id = fields.Many2one('stock.warehouse', string='Dépôt d’origine', required=True)
    destination_partner_id = fields.Many2one('res.partner', string='Client destination', required=True)

    distance_km = fields.Float(string='Distance (km)', readonly=True)
    duration_min = fields.Float(string='Durée (min)', readonly=True)

    _sql_constraints = [
        ('unique_pair', 'unique(origin_warehouse_id, destination_partner_id)', 'Cette distance est déjà enregistrée.')
    ]

    @api.model
    def get_or_create_distance(self, origin_wh, dest_partner):
        existing = self.search([
            ('origin_warehouse_id', '=', origin_wh.id),
            ('destination_partner_id', '=', dest_partner.id)
        ], limit=1)

        if existing:
            return {
                "distance_km": existing.distance_km,
                "duration_min": existing.duration_min,
            }

        # Récupération des coordonnées
        lat1 = origin_wh.partner_id.partner_latitude
        lon1 = origin_wh.partner_id.partner_longitude
        lat2 = dest_partner.partner_latitude
        lon2 = dest_partner.partner_longitude

        if not all([lat1, lon1, lat2, lon2]):
            raise ValueError("Coordonnées manquantes pour le dépôt ou le client.")

        api_key = self.env['ir.config_parameter'].sudo().get_param(GRAPHHOPPER_KEY_PARAM)
        if not api_key:
            raise UserError(
                "Clé API GraphHopper manquante : renseignez le paramètre système "
                f"« {GRAPHHOPPER_KEY_PARAM} » (Paramètres > Technique > Paramètres système)."
            )

        try:
            url = "https://graphhopper.com/api/1/route"
            params = {
                "point": [f"{lat1},{lon1}", f"{lat2},{lon2}"],
                "vehicle": "car",
                "locale": "fr",
                "calc_points": "false",
                "key": api_key
            }
            response = requests.get(url, params=params)
            response.raise_for_status()
            data = response.json()

            distance = round(data['paths'][0]['distance'] / 1000, 2)
            duration = round(data['paths'][0]['time'] / 60000, 2)

            self.create({
                "origin_warehouse_id": origin_wh.id,
                "destination_partner_id": dest_partner.id,
                "distance_km": distance,
                "duration_min": duration,
            })

            return {
                "distance_km": distance,
                "duration_min": duration,
            }

        except Exception as e:
            _logger.error(f"Erreur GraphHopper : {e}")
            raise ValueError("Échec de récupération des distances via GraphHopper.")
