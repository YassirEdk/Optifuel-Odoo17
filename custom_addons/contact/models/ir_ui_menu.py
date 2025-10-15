from odoo import models

class MenuAccessRestriction(models.Model):
    _inherit = 'ir.ui.menu'


# overriding the built-in _filter_visible_menus
    def _filter_visible_menus(self):
        visible_menus = super()._filter_visible_menus()

        if self.env.user.has_group('contact.group_logistics'):
            allowed_menu_xml_ids = [
                'logistique.menu_logistique_root',
                'logistique.menu_logistique_commandes',
                'logistique.menu_logistique_camions',
                'logistique.menu_logistique_affectation',
                'logistique.menu_affectation_commandes_sel',
                'logistique.menu_affectation_camions_sel',
                'logistique.menu_affectation_export',
                'logistique.menu_logistique_export_historique',
                'logistique.menu_logistique_voyages',
                'logistique.menu_distance_matrix',
            ]

            allowed_menus = self.env['ir.ui.menu']
            for xml_id in allowed_menu_xml_ids:
                menu = self.env.ref(xml_id, raise_if_not_found=False)
                if menu:
                    allowed_menus |= menu

            # Only show allowed menus
            visible_menus = visible_menus & allowed_menus

        return visible_menus
