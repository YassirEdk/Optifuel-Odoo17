# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from odoo.exceptions import UserError            # ✅ pour des messages « propres »

class StockVoyage(models.Model):
    _name = 'stock.voyage'
    _description = 'Voyage de livraison'

    # --------------------------------------------------
    # Champs principaux
    # --------------------------------------------------
    name = fields.Char("Référence", required=True, default='Nouveau')
    camion_id = fields.Many2one('fleet.vehicle', "Camion")
    picking_ids = fields.One2many('stock.picking', 'voyage_id', "Livraisons")
    company_id = fields.Many2one(
        'res.company', "Société", default=lambda self: self.env.company, index=True)

    date_voyage            = fields.Date("Date du voyage")
    date_confirmation      = fields.Datetime("Date de confirmation")
    date_chargement        = fields.Datetime("Date de chargement (réel)")
    date_chargement_fictif = fields.Datetime("Date de chargement (fictif)")
    date_livraison         = fields.Datetime("Date de livraison", compute="_compute_date_livraison", store=True)
    depot_chargement_id    = fields.Many2one('stock.warehouse', "Dépôt de chargement")

    state = fields.Selection([
        ('draft',     'Brouillon'),
        ('validated', 'Validé'),
        ('loaded',    'Chargé'),
        ('delivered', 'Livré'),
        ('cancel',    'Annulé'),
    ], string="Statut", default='draft')
# ##############
    # kilometrage_total = fields.Float(string="Kilométrage Total", compute="_compute_kilometrage_total", store=True)

    # @api.depends('picking_ids')
    # def _compute_kilometrage_total(self):
    #     for record in self:
    #         total_km = 0.0
    #         try:
    #             if 'distance.matrix' in self.env:
    #                 DistanceMatrix = self.env['distance.matrix']
    #                 for picking in record.picking_ids:
    #                     if picking.partner_id and record.depot_chargement_id:
    #                         distance = DistanceMatrix.search([
    #                             ('destination_partner_id', '=', picking.partner_id.id),
    #                             ('origin_warehouse_id', '=', record.depot_chargement_id.id)
    #                         ], limit=1)
    #                         if distance:
    #                             total_km += distance.distance_km
    #             else:
    #                 _logger.warning("Module 'logistique' not installed - skipping distance calculation")
    #         except Exception as e:
    #             _logger.error(f"Distance calculation error: {str(e)}")
    #         record.kilometrage_total = total_km
# ################### 
    # --------------------------------------------------
    # Calculs
    # --------------------------------------------------
    @api.depends('picking_ids.state')
    def _compute_date_livraison(self):
        for voyage in self:
            voyage.date_livraison = (
                fields.Datetime.now()
                if voyage.picking_ids and all(p.state == 'done' for p in voyage.picking_ids)
                else False
            )

    # --------------------------------------------------
    # Contraintes (messages lisibles)
    # --------------------------------------------------
    @api.constrains('date_voyage', 'date_chargement')
    def _check_chargement_after_voyage(self):
        """Empêche d’enregistrer si la date de chargement < date du voyage."""
        for rec in self:
            if rec.date_voyage and rec.date_chargement and \
               rec.date_chargement.date() < rec.date_voyage:
                raise UserError(
                    _("La **date de chargement** ne peut pas être antérieure "
                      "à la **date du voyage**.")
                )

    # --------------------------------------------------
    # Actions
    # --------------------------------------------------
    def action_validate(self):
        """Passe à *validé* et renseigne la date de confirmation."""
        for voyage in self.filtered(lambda v: v.state == 'draft'):
            voyage.write({
                'state': 'validated',
                'date_confirmation': fields.Datetime.now(),
            })
    def action_cancel(self):
       """
       Passe le(s) voyage(s) à l’état *Annulé*.
       - On empêche d’annuler si le voyage est déjà livré.
       - On laisse la trace des dates pour l’historique, mais on
         pourrait aussi les remettre à `False` si besoin.
       """
       for voyage in self:
           if voyage.state == "delivered":
               raise UserError(
                   _("Impossible d'annuler un voyage déjà livré.")
               )
           if voyage.state != "cancel":
               voyage.state = "cancel"
    # ------------------------------------------------------------------
    # Pop-up « Confirmer chargement »  (wizard)
    # ------------------------------------------------------------------
    def open_confirm_chargement_wizard(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Confirmer le chargement'),
            'res_model': 'voyage.confirm.chargement.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_voyage_id': self.id,
                'default_date_chargement': fields.Datetime.now(),
            },
        }

    # ------------------------------------------------------------------
    # Bouton direct (si tu l’utilises sans wizard)
    # ------------------------------------------------------------------
    def action_confirm_chargement(self):
        for voyage in self.filtered(lambda v: v.state == 'validated'):
            if not voyage.date_chargement_fictif:
                raise UserError(
                    _("Veuillez renseigner la **Date de chargement (fictif)**.")
                )
            if voyage.date_voyage and voyage.date_chargement_fictif.date() < voyage.date_voyage:
                raise UserError(
                    _("La **Date de chargement (fictif)** doit être "
                      "postérieure ou égale à la **Date du voyage**.")
                )

            voyage.write({
                'date_chargement': voyage.date_chargement_fictif,
                'state': 'loaded',
            })

    # ================================================================
# stock.voyage  –  bouton « Confirmer livraison »
# ================================================================


    # ------------------------------------------------------------------
    # POP-UP « Confirmer la livraison »
    # ------------------------------------------------------------------
    def open_confirm_livraison_wizard(self):
        self.ensure_one()
        if self.state != "loaded":
            raise UserError(_("Le voyage doit être à l’état *Chargé*."))
        return {
            "type":      "ir.actions.act_window",
            "name":      _("Confirmer la livraison"),
            "res_model": "voyage.confirm.livraison.wizard",
            "view_mode": "form",
            "target":    "new",
            "context":   {"default_voyage_id": self.id},
        }


## ================================================================
# Wizard – en-tête livraisonnnnnnnnnnnnnnnnn
# ================================================================

class VoyageConfirmLivraisonWizard(models.TransientModel):
    _name = "voyage.confirm.livraison.wizard"
    _description = "Assistant de confirmation de livraison"

    voyage_id = fields.Many2one(
        "stock.voyage", required=True, readonly=True)
    line_ids = fields.One2many(
        "voyage.confirm.livraison.wizard.line",
        "wizard_id",
        string="Mouvements",
        copy=False,
    )

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        voyage = self.env['stock.voyage'].browse(
            self.env.context.get('default_voyage_id'))
        if not voyage:
            return res

        lines = []
        for picking in voyage.picking_ids:
            for mv in picking.move_ids_without_package:
                # Only include moves that have a compartment index
                if hasattr(mv, 'compartiment_index'):
                    lines.append((0, 0, {
                        "move_id": mv.id,
                        "product_id": mv.product_id.id,
                        "compartment": mv.compartiment_index,
                        "qty_demand": mv.product_uom_qty,
                        "qty_delivered_real": mv.product_uom_qty,  # Use current value
                    }))

        res.update({"voyage_id": voyage.id, "line_ids": lines})
        return res

    def action_confirm(self):
        self.ensure_one()
        voyage = self.voyage_id

        for line in self.line_ids.filtered(lambda l: l.product_id):
            if line.qty_delivered_real < 0:
                raise UserError(_("Les quantités doivent être positives."))
            if line.qty_delivered_real > line.qty_demand:
                raise UserError(_(
                    "La quantité livrée réelle (%(real)s) dépasse la demande "
                    "(%(dem)s) pour le produit %(prod)s.",
                    real=line.qty_delivered_real,
                    dem=line.qty_demand,
                    prod=line.product_id.display_name,
                ))
            if not line.move_id:
                raise UserError(_("Le mouvement de stock est manquant pour le produit %s." % line.product_id.name))
            # Update the custom field on the stock.move
            if line.move_id:
                line.move_id.qty_delivered_real = line.qty_delivered_real

        # Validate pickings
        for picking in voyage.picking_ids.filtered(
                lambda p: p.state not in ('done', 'cancel')):
            if picking.state in ('draft', 'confirmed'):
                picking.action_confirm()
            if picking.state == 'confirmed':
                picking.action_assign()
            
            # Set done quantities based on our custom field
            for mv in picking.move_ids_without_package:
                if hasattr(mv, 'qty_delivered_real') and mv.qty_delivered_real > 0:
                    # Set the standard done quantity to our custom value
                    if mv.product_uom_qty > mv.qty_delivered_real:
                        mv.product_uom_qty = mv.qty_delivered_real
                        # mv.product_qty = mv.qty_delivered_real
                    mv.quantity = mv.qty_delivered_real
            
            picking.button_validate()
            # picking._action_done()

        voyage.write({
            "state": "delivered",
            "date_livraison": fields.Datetime.now(),
        })
        # return {"type": "ir.actions.act_window_close"}


# ================================================================
# Wizard – lignes
# ================================================================
class VoyageConfirmLivraisonWizardLine(models.TransientModel):
    _name = "voyage.confirm.livraison.wizard.line"
    _description = "Détail de livraison"

    wizard_id = fields.Many2one(
        "voyage.confirm.livraison.wizard",
        ondelete="cascade",
        required=True,
    )

    move_id = fields.Many2one("stock.move", string="Mouvement", required=True)
    product_id = fields.Many2one("product.product", string="Produit", readonly=True)
    compartment = fields.Integer(string="Compart.", readonly=True)

    qty_demand = fields.Float(
        string="Demandé",
        digits="Product Unit of Measure",
        readonly=True,
    )
    qty_delivered_real = fields.Float(
        string="Livré réel",
        digits="Product Unit of Measure",
    )



#end  liveaison












# -----------------------------------------------------------------------
# Wizard – pop-up de confirmation du chargement
# -----------------------------------------------------------------------
class VoyageConfirmChargementWizard(models.TransientModel):
    _name = 'voyage.confirm.chargement.wizard'
    _description = 'Assistant de confirmation de chargement'

    voyage_id       = fields.Many2one('stock.voyage', required=True, ondelete='cascade')
    date_chargement = fields.Datetime("Date de chargement", required=True)

    def action_confirm(self):
        self.ensure_one()
        voyage = self.voyage_id

        # Contrôle ici aussi, pour l’utilisateur
        if voyage.date_voyage and self.date_chargement.date() < voyage.date_voyage:
            raise UserError(
                _("La **date de chargement** doit être postérieure "
                  "ou égale à la **date du voyage**.")
            )

        voyage.write({
            'date_chargement': self.date_chargement,
            'state': 'loaded',
        })
        return {'type': 'ir.actions.act_window_close'}

        
    
