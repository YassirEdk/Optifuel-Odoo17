from odoo import models, fields, api, _


class FleetVehicleCompartment(models.Model):
    _name = "fleet.vehicle.compartment"
    _description = "Compartiment de camion"
    _order = "sequence"

    vehicle_id = fields.Many2one(
        "fleet.vehicle", string="Camion", required=True, ondelete="cascade"
    )
    sequence  = fields.Integer(string="N°", default=0)     # 0,1,2…
    capacity  = fields.Float(string="Capacité (m³)", required=True)

    name = fields.Char(string="Nom", compute="_compute_name", store=True)

    # nom = 'Compartiment 0', 'Compartiment 1', …
    @api.depends("sequence")
    def _compute_name(self):
        for rec in self:
            rec.name = _("Compartiment %s") % rec.sequence

    # attribue automatiquement le prochain rang si vide
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            # quand la clé n’est pas présente OU vaut 0/null/vide
            if not vals.get("sequence"):
                last = self.search(
                    [("vehicle_id", "=", vals.get("vehicle_id"))],
                    order="sequence desc", limit=1
                )
                vals["sequence"] = (last.sequence + 1) if last else 0
        return super().create(vals_list)


    # re-numérote 0..n-1 après suppression
    def unlink(self):
        vehicles = self.mapped("vehicle_id")
        res = super().unlink()
        for veh in vehicles:
            for idx, comp in enumerate(
                    veh.compartment_ids.sorted("sequence"), start=0):
                comp.sequence = idx
        return res