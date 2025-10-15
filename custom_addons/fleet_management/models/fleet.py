from odoo import models, fields, api
from odoo.exceptions import ValidationError
import logging

_logger = logging.getLogger(__name__)

class FleetVehicle(models.Model):
    _inherit = 'fleet.vehicle'

    depot_id = fields.Many2one(
    "stock.warehouse",
    string="Dépôt",
    help="Entrepôt dans lequel le camion est stationné",
    )
    solo = fields.Boolean(string="Solo")
    grand_camion = fields.Boolean(string="Grand Camion")
    f_propre = fields.Boolean(string="Flotte Propre")
    priver = fields.Boolean(string="Transport Privé")

    max_capacity = fields.Float(string='Capacité max (tonnes)')
    pompe = fields.Boolean(string='Pompe')

    statut = fields.Selection([
        ('available', 'Disponible'),
        ('unavailable', 'Non disponible'),
        ('in_repair', 'En réparation'),
        ('selectionner', 'Selectionnée'),  # ✅ New option
    ], string='Statut', default='available')


    weekly_distance = fields.Integer(string="Distance cette semaine (km)")
    blocked_by_km = fields.Boolean(string="Blocked by KM", default=False)

    
    @api.constrains('statut')
    def _check_statut_change(self):
        for record in self:
            # If the current value is not selectionner, no restriction
            if record._origin.statut == 'selectionner' and record.statut != 'selectionner':
                raise ValidationError(
                    "🚫 You cannot change the statut of a truck that is already 'Selectionnée'."
                )

    @api.model
    def _reset_weekly_distance(self):
        vehicles = self.search([])
        updated = 0

        for vehicle in vehicles:
            _logger.warning(f"Before reset → {vehicle.name}: statut={vehicle.statut}, weekly_distance={vehicle.weekly_distance}, blocked_by_km={vehicle.blocked_by_km}")

            was_blocked_by_km = vehicle.blocked_by_km
            was_unavailable = vehicle.statut == 'unavailable'

            if vehicle.weekly_distance != 0 or was_blocked_by_km:
                vehicle.write({
                    'weekly_distance': 0,
                    'blocked_by_km': False,
                })
                _logger.info(f"Reset distance and blocked_by_km for {vehicle.name}")

                # Force statut change if needed
                if was_blocked_by_km and vehicle.statut != 'in_repair':
                    _logger.warning(f"✳️ Changing statut of {vehicle.name} to 'available'")
                    vehicle.write({'statut': 'available'})
                    updated += 1
                elif was_unavailable and vehicle.statut != 'in_repair':
                    _logger.warning(f"✅ Forcing statut of {vehicle.name} from 'unavailable' to 'available'")
                    vehicle.write({'statut': 'available'})
                    updated += 1

        _logger.info(f"✅ Weekly distance reset done. {updated} vehicles updated.")

    @api.model
    def action_reset_weekly_distance(self):
        self._reset_weekly_distance()
        return True
    
    compartment_ids = fields.One2many(
        "fleet.vehicle.compartment",
        "vehicle_id",
        string="Compartiments",
    )


    selected_by = fields.Many2one(
    "res.users",
    string="Sélectionné par",
    readonly=True
    )
    @api.model  
    def _search(self, domain, offset=0, limit=None, order=None):
        if self.env.user.has_group('base.group_user'):
            domain += ['|',
                   ('statut', '=', 'available'),
                   ('selected_by', '=', self.env.uid)]
        return super()._search(domain, offset=offset, limit=limit, order=order)

    def action_lock(self):
        """Set vehicle status to 'selectionner' (Sélectionnée) and record user"""
        for rec in self:
            rec.write({
                'statut': 'selectionner',
                'selected_by': self.env.user.id
            })
            

    def action_unlock(self):
        """Set vehicle status to 'available' (Disponible) and clear user"""
        for rec in self:
            rec.write({
                'statut': 'available',
                'selected_by': False
        })

    kanban_group = fields.Char(
        compute="_compute_kanban_group",
        store=True,
        string="Group Kanban"
    )

    @api.depends('statut')
    def _compute_kanban_group(self):
        for record in self:
            if record.statut == 'selectionner':
                record.kanban_group = 'Selectionnée'
            elif record.statut == 'available':
                record.kanban_group = 'Disponible'
            elif record.statut == 'unavailable':
                record.kanban_group = 'Non disponible'
            elif record.statut == 'in_repair':
                record.kanban_group = 'En réparation'
            else:
                record.kanban_group = 'Autre'

    kanban_compartment_data = fields.Json(
        compute="_compute_kanban_compartment_data", readonly=True, store=False
    )

    @api.depends('compartment_ids.capacity')
    def _compute_kanban_compartment_data(self):
        for rec in self:
            rec.kanban_compartment_data = [
                {"capacity": comp.capacity} for comp in rec.compartment_ids.sorted("sequence")
            ]