# -*- coding: utf-8 -*-
from odoo import models, fields

class AffectationExportHistorique(models.Model):
    _name = 'affectation.export.historique'
    _description = "Historique des exports pour l'affectation MILP"

    name              = fields.Char(string="Nom", required=True)
    date_export       = fields.Datetime(string="Date d’export", default=fields.Datetime.now)
    export_commandes  = fields.Text(string="Données Commandes", required=True)
    export_camions    = fields.Text(string="Données Camions", required=True)
    export_depots     = fields.Text(string="Données Dépôts", required=True)
    export_json       = fields.Text(string="Export JSON complet")          # ← NEW
    result_output     = fields.Text(string="Résultat de l’optimisation")   # ← YOU ALREADY HAD

