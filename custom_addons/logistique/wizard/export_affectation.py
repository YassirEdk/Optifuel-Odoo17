from odoo import models, fields, api, _
import logging
import json
import pprint  # <--- utile pour pprint_dict

_logger = logging.getLogger(__name__)

def pprint_dict(data):
    """Utilitaire pour formater un dictionnaire de manière lisible"""
    return pprint.pformat(data, indent=2, width=120, sort_dicts=False)

class AffectationExportWizard(models.Model):
    _name = "affectation.export.wizard"
    _description = "Export Affectation"

    date_voyage_fectif = fields.Date(string="Date du voyage  souhaitée")
    order_ids = fields.Many2many(
        'sale.order',
        string="Commandes sélectionnées",
        domain=[('selection_state', '=', 'selectionner')]
    )
    vehicle_ids = fields.Many2many(
        'fleet.vehicle',
        string="Camions sélectionnés",
        domain=[('statut', '=', 'selectionner')]
    )

    @api.model
    def default_get(self, fields):
        res = super().default_get(fields)
        if self.env.context.get('pre_fill_selected'):
            orders = self.env['sale.order'].search([('selection_state', '=', 'selectionner')])
            vehicles = self.env['fleet.vehicle'].search([('statut', '=', 'selectionner')])
            res['order_ids'] = [(6, 0, orders.ids)]
            res['vehicle_ids'] = [(6, 0, vehicles.ids)]
        return res

    def action_export_json(self):
        commandes_json = {}
        for order in self.order_ids:
            DG = DE = TDGMin = TDGMax = TDEMin = TDEMax = 0.0
            total_qty = 0.0

            for line in order.order_line:
                qty = line.product_uom_qty
                name = line.product_id.name.lower()
                total_qty += qty

                if 'gasoil' in name or 'dg' in name:
                    DG = qty
                    TDGMin = line.flexibility_min
                    TDGMax = line.flexibility_max
                elif 'ssp' in name or 'de' in name:
                    DE = qty
                    TDEMin = line.flexibility_min
                    TDEMax = line.flexibility_max

            partner = order.partner_id

            commandes_json[order.id] = {
                'DG': DG,
                'DE': DE,
                'Qtotal': total_qty,
                'TDGMin': TDGMin,
                'TDGMax': TDGMax,
                'TDEMin': TDEMin,
                'TDEMax': TDEMax,
                'Prive': int(bool(partner.priver)),
                'Pompe': int(bool(partner.prefere_pompe)),
                'solo': int(bool(partner.solo)),
                'normal': int(bool(partner.grand_camion)),
                'posilat': partner.partner_latitude or 0.0,
                'posilong': partner.partner_longitude or 0.0,
                'type': "Normal",
            }

        camions_json = {}
        for vehicle in self.vehicle_ids:
            matricule = vehicle.name.split('/')[-1].upper().strip()
            compartiments = [c.capacity for c in vehicle.compartment_ids]

            camions_json[matricule] = {
                'depot': vehicle.depot_id.name.upper().replace(" ", "") if vehicle.depot_id else "UNKNOWN",
                'Compartiment': compartiments,
                'Pompe': int(bool(vehicle.pompe)),
                'Prive': int(bool(vehicle.priver)),
                'Normal': int(bool(vehicle.grand_camion)),
                'solo': int(bool(vehicle.solo)),
                'kilometrage': vehicle.odometer or 0.0,
                'km_30j': vehicle.weekly_distance or 0.0,
            }

        depots_json = {}
        for depot in self.env['stock.warehouse'].search([]):
            name = depot.name.upper().replace(" ", "")
            depots_json[name] = {
                'posilat': depot.partner_id.partner_latitude or 0.0,
                'posilong': depot.partner_id.partner_longitude or 0.0,
            }

        export_data = {
            'commandes_json': commandes_json,
            'camions_json': camions_json,
            'depots_json': depots_json,
        }

        # ✅ Logging après déclaration de pprint_dict
        _logger.info("📦 commandes_json =\ncommandes_json = %s", pprint_dict(commandes_json))
        _logger.info("🚛 camions_json =\ncamions_json = %s", pprint_dict(camions_json))
        _logger.info("🏢 depots_json =\ndepots_json = %s", pprint_dict(depots_json))
        # ← Déclarez export_name juste ici
        export_name = _('Export %s') % fields.Datetime.now()
       # 1️⃣ Création de l’historique
        hist = self.env['affectation.export.historique'].create({
            'name':             export_name,
            'export_commandes': json.dumps(commandes_json, indent=2),
            'export_camions':   json.dumps(camions_json,   indent=2),
            'export_depots':    json.dumps(depots_json,    indent=2),
            'export_json':      json.dumps(export_data,    indent=2),
        })

        # 2️⃣ Lancement direct de l’optimisation
        self.env['affectation.optimisation'].with_context(
            date_voyage_fectif=self.date_voyage_fectif
        ).create({
            'historique_id': hist.id,
        }).action_run_affectation()

        # 3️⃣ Ouvrir la fiche historique pour voir le résultat
        return {
            'type':     'ir.actions.act_window',
            'res_model':'affectation.export.historique',
            'res_id':   hist.id,
            'view_mode':'form',
            'target':   'current',
        }