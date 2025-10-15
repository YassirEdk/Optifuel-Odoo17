# -*- coding: utf-8 -*-
# models/sale_order.py
from odoo import models, fields, api
import json


class SaleOrderInherit(models.Model):
    _inherit = "sale.order"

    # ------------------------------------------------------------------
    #  ÉTAT SUPPLÉMENTAIRE
    # ------------------------------------------------------------------
    state = fields.Selection(
        selection_add=[("selectionner", "Selectionner")],
        ondelete={"selectionner": "set default"},
    )
    selection_state = fields.Selection(
        selection=[
            ("non_selectionner", "Non Selectionner"),
            ("selectionner", "Selectionner"),

        ],
        string="Selection State",
        default="non_selectionner",
    )
    selected_by = fields.Many2one(
    "res.users",
    string="Sélectionné par",
    readonly=True
    )
    # ------------------------------------------------------------------
    #  PRODUITS : texte (héritage) + JSON (pour images)
    # ------------------------------------------------------------------
    product_lines_display = fields.Text(
        string="Produits (texte)",
        compute="_compute_product_lines_display",
        store=False,
    )
    product_lines_json = fields.Text(            # ← nouveau
        string="Produits (JSON)",
        compute="_compute_product_lines_json",
        store=False,
    )

    # ------------------------------------------------------------------
    #  VERROUILLAGE
    # ------------------------------------------------------------------
    is_locked = fields.Boolean("Locked", default=False)
    locked_by_id = fields.Many2one("res.users", string="Locked by", readonly=True)

    # ------------------------------------------------------------------
    #  COMPUTES
    # ------------------------------------------------------------------
    @api.depends("order_line.product_id", "order_line.product_uom_qty")
    def _compute_product_lines_display(self):
        """Ancien affichage : une ligne par produit, séparateur \\n."""
        for order in self:
            order.product_lines_display = "\n".join(
                f"{l.product_id.display_name} ({l.product_uom_qty})"
                for l in order.order_line
                if l.product_id
            )

    @api.depends("order_line.product_id", "order_line.product_uom_qty")
    def _compute_product_lines_json(self):
        """Petit payload JSON (id, nom, qty) pour la vue Kanban."""
        for order in self:
            payload = [
                {
                    "pid": l.product_id.id,
                    "name": l.product_id.display_name,
                    "qty": l.product_uom_qty,
                }
                for l in order.order_line
                if l.product_id
            ]
            order.product_lines_json = json.dumps(payload)

    # ------------------------------------------------------------------
    #  ACTIONS
    # ------------------------------------------------------------------

    @api.model
    def _search(self, domain, offset=0, limit=None, order=None):
        # Filtre dynamique : seules les commandes non sélectionnées ou sélectionnées par moi
        if self.env.user.has_group('base.group_user'):
            domain += ['|',
                       ('selection_state', '=', 'non_selectionner'),
                       ('selected_by', '=', self.env.uid)]
        return super(SaleOrderInherit, self)._search(domain, offset=offset, limit=limit, order=order)
    

    def action_lock(self):
        for order in self:
            order.write({
                "selection_state": "selectionner",
                "selected_by": self.env.user.id,
            })

    def action_unlock(self):
        for order in self:
            order.write({
                "selection_state": "non_selectionner",
                "selected_by": False,  # Réinitialise l'utilisateur
            })

    # --- Quantité (démonstration) --------------------------------------
    def action_increase_qty(self):
        for line in self.order_line:
            line.product_uom_qty += 1

    def action_decrease_qty(self):
        for line in self.order_line:
            if line.product_uom_qty > 1:
                line.product_uom_qty -= 1

    # --- Flexibilité (si le champ existe) ------------------------------
    def action_increase_flex(self):
        for order in self:
            if hasattr(order, "flexibilite"):
                order.flexibilite += 1

    def action_decrease_flex(self):
        for order in self:
            if hasattr(order, "flexibilite") and order.flexibilite > 0:
                order.flexibilite -= 1
