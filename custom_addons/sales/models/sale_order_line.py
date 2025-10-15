# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    # ------------------------------------------------------------------
    #  Champs flexibilité
    # ------------------------------------------------------------------
    flexibility_min = fields.Float(string="Flexibilité Min")
    flexibility_max = fields.Float(string="Flexibilité Max")

    logistic_flex_display = fields.Char(
        string="Logistic Flex Display",
        compute="_compute_logistic_flex_display",
        store=False,
    )

    # indique si les deux champs doivent être readonly dans la vue
    flex_readonly = fields.Boolean(
        string="Flex Read-only", compute="_compute_flex_readonly", store=False
    )

    # ------------------------------------------------------------------
    #  Helpers
    # ------------------------------------------------------------------
    @api.depends("order_id.partner_id.load_flexibility")
    def _compute_logistic_flex_display(self):
        for line in self:
            line.logistic_flex_display = (
                "✔ Oui" if line.order_id.partner_id.load_flexibility else "✘ Non"
            )

    @api.depends("order_id.partner_id.load_flexibility")
    def _compute_flex_readonly(self):
        """readonly si le client n’autorise pas la flexibilité."""
        for line in self:
            line.flex_readonly = not line.order_id.partner_id.load_flexibility
            if line.flex_readonly:
                line.flexibility_min = line.flexibility_max = 0

    def _extract_product_key(self, product):
        """Renvoie 'gasoil', 'ssp' ou '' selon code interne ou nom."""
        if not product:
            return ""
        code = (product.default_code or "").strip().lower()
        if code in {"gasoil", "ssp"}:
            return code
        name = (product.name or "").strip().lower()
        if name.startswith("gasoil"):
            return "gasoil"
        if name.startswith("ssp"):
            return "ssp"
        return ""

    # ------------------------------------------------------------------
    #  Onchange
    # ------------------------------------------------------------------
    @api.onchange("order_id.partner_id.load_flexibility")
    def _onchange_partner_load_flex(self):
        for line in self:
            if line.flex_readonly:
                line.flexibility_min = line.flexibility_max = 0

    @api.onchange("product_id")
    def _onchange_set_flex_defaults(self):
        for line in self:
            if line.flexibility_min or line.flexibility_max:
                continue  # l’utilisateur a déjà saisi quelque chose
            if line.flex_readonly:
                line.flexibility_min = line.flexibility_max = 0
                continue
            key = self._extract_product_key(line.product_id)
            if key == "gasoil":
                line.flexibility_min, line.flexibility_max = -3, 3
            elif key == "ssp":
                line.flexibility_min, line.flexibility_max = -1, 1

    # ------------------------------------------------------------------
    #  Contrainte
    # ------------------------------------------------------------------
    @api.constrains(
        "flexibility_min", "flexibility_max",
        "product_id", "order_id.partner_id.load_flexibility"
    )
    def _check_flexibility_range(self):
        for line in self:
            # flexibilité interdite → 0 obligatoire
            if line.flex_readonly:
                if line.flexibility_min or line.flexibility_max:
                    raise ValidationError(
                        _("%s : la flexibilité n’est pas autorisée pour ce client ; "
                          "Min et Max doivent rester à 0.")
                        % line.product_id.display_name
                    )
                continue

            # flexibilité autorisée → bornes selon produit
            key = self._extract_product_key(line.product_id)
            if key == "gasoil":
                amin, amax = -3, 3
                msg = _("%s : la flexibilité doit être comprise entre –3 et +3.")
            elif key == "ssp":
                amin, amax = -1, 1
                msg = _("%s : la flexibilité doit être comprise entre –1 et +1.")
            else:
                continue  # pas de contrainte pour les autres articles

            if not (amin <= line.flexibility_min <= 0) or not (0 <= line.flexibility_max <= amax):
                raise ValidationError(msg % line.product_id.display_name)



    def action_save_line(self):
        _logger.info(f"Sauvegarde manuelle déclenchée pour la ligne ID={self.id}")
        return True