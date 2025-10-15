from odoo import models, fields, api, _
import json
import time
from pulp import (
    LpProblem, LpMaximize, LpVariable,
    lpSum, LpBinary, LpContinuous, value, PULP_CBC_CMD
)
from itertools import product
import pandas as pd

class AffectationOptimisation(models.Model):
    _name = "affectation.optimisation"
    _description = "Lancement de l'affectation MILP"

    historique_id = fields.Many2one('affectation.export.historique', string="Export à utiliser", required=True,ondelete='cascade')

    def action_run_affectation(self):
        start_time = time.time()
        data = json.loads(self.historique_id.export_json)
        raw_cmdes = json.loads(self.historique_id.export_commandes)
        commandes_json = { int(k): v for k, v in raw_cmdes.items() }

        raw_camions = json.loads(self.historique_id.export_camions)
        camions_json = { k: v for k, v in raw_camions.items() }

        raw_depots = json.loads(self.historique_id.export_depots)
        depots_json = { k: v for k, v in raw_depots.items() }
###################################
        # === DISTANCE CALCULÉES VIA GRAPHHOPPER ===
        distance_model = self.env['distance.matrix']
        distances_json = {}

        for cmd_id, cmd in commandes_json.items():
            client = self.env['res.partner'].search([
                ('partner_latitude', '=', cmd['posilat']),
                ('partner_longitude', '=', cmd['posilong'])
            ], limit=1)

            for camion_id, camion_data in camions_json.items():
                depot_name = camion_data["depot"]
                depot = self.env['stock.warehouse'].search([('name', 'ilike', depot_name)], limit=1)

                if not depot or not client:
                    continue
                #Distance récupérée (depuis distance.matrix ou API GraphHopper) :
                result = distance_model.get_or_create_distance(depot, client)
                distances_json[(depot.name, int(cmd_id))] = result

        # --- Prétraitement pour uniformiser les clés en tuples (str,int) ou (int,int) ---
        # redre les distance symetrique (A, B) = (B, A)
        distances_sym = distances_json.copy()
        for (i,j), vals in list(distances_json.items()):
            distances_sym[(j,i)] = vals.copy()
################################################
        # === 2. Calcul de can_exact (tolérance « exacte ») ===
        can_exact = {}
        for o, od in commandes_json.items():
            DG_req, DE_req = od["DG"], od["DE"]
            for c, cd in camions_json.items():
                caps = cd["Compartiment"]
                exact = False
                for assign in product((0,1,2), repeat=len(caps)):
                    dg_sum = sum(caps[i] for i,a in enumerate(assign) if a==1)
                    de_sum = sum(caps[i] for i,a in enumerate(assign) if a==2)
                    if dg_sum == DG_req and de_sum == DE_req:
                        exact = True
                        break
                can_exact[(o,c)] = exact

        # === 3. Conversion JSON → structures PuLP ===
        commandes = {
            o: {"DG":d["DG"], "DE":d["DE"],
                "TDGMin":d["TDGMin"], "TDGMax":d["TDGMax"],
                "TDEMin":d["TDEMin"], "TDEMax":d["TDEMax"],
                "Prive":d["Prive"], "Pompe":d["Pompe"], "solo":d["solo"]}
            for o,d in commandes_json.items()
        }
        camions = {
            c: {"depot":d["depot"],
                "Compartiment":[float(x) for x in d["Compartiment"]],
                "Pompe":d["Pompe"], "Prive":d["Prive"],
                "Normal":d["Normal"], "solo":d["solo"]}
            for c,d in camions_json.items()
        }
        depots = list(depots_json.keys())
        distances = distances_json

        # Historique km
        km_j1  = {c:d["kilometrage"] for c,d in camions_json.items()}
        km_30j = {c:d["km_30j"]     for c,d in camions_json.items()}

        # Distances symétriques
        distances_sym = distances_json.copy()
        for (i,j), vals in list(distances_json.items()):
            distances_sym[(j,i)] = vals.copy()

        # Sets
        C = list(camions)
        O = list(commandes)
        D = depots
        P = O + D
        A = [(i,j) for i in P for j in P if i!=j]
        comp = {c:list(range(len(camions[c]["Compartiment"]))) for c in C}

        # === 4. Modélisation MILP ===
        prob = LpProblem("Affectation_Equitable", LpMaximize)

        # Variables...
        x     = LpVariable.dicts("x",   [(o,c) for o in O for c in C], cat=LpBinary)
        yDG   = LpVariable.dicts("yDG", [(o,c,k) for o in O for c in C for k in comp[c]], cat=LpBinary)
        yDE   = LpVariable.dicts("yDE", [(o,c,k) for o in O for c in C for k in comp[c]], cat=LpBinary)
        qDG_k = LpVariable.dicts("qDG", [(o,c,k) for o in O for c in C for k in comp[c]], lowBound=0, cat=LpContinuous)
        qDE_k = LpVariable.dicts("qDE", [(o,c,k) for o in O for c in C for k in comp[c]], lowBound=0, cat=LpContinuous)
        z     = LpVariable.dicts("z",   [(c,i,j) for c in C for (i,j) in A], cat=LpBinary)
        u     = LpVariable.dicts("u",   C, cat=LpBinary)
        t     = LpVariable.dicts("t",   [(c,o) for c in C for o in O], lowBound=0, upBound=len(O), cat=LpContinuous)

        new_km  = LpVariable.dicts("new_km",  C, lowBound=0, cat=LpContinuous)
        bal_j1  = LpVariable.dicts("bal_j1",  C, lowBound=0, cat=LpContinuous)
        bal_30j = LpVariable.dicts("bal_30j", C, lowBound=0, cat=LpContinuous)

        # === 5. Objetif ===
        eps = 1e-4
        lambda_fair = 1e-2
        base_tonnage  = lpSum(qDG_k[o,c,k] + qDE_k[o,c,k]
                              for o in O for c in C for k in comp[c])
        base_distance = lpSum(distances_sym[(i,j)]["distance_km"] * z[c,i,j]
                              for c in C for (i,j) in A if (i,j) in distances_sym)
        prob += base_tonnage - eps*base_distance - lambda_fair*lpSum(bal_j1[c]+bal_30j[c] for c in C)

        # === 6. Contraintes ===

        # 6.1 Affectation + tolérances dynamiques
        for o in O:
            prob += lpSum(x[o,c] for c in C) <= 1
            for c in C:
                if can_exact[(o,c)]:
                    prob += lpSum(qDG_k[o,c,k] for k in comp[c]) == commandes[o]["DG"] * x[o,c]
                    prob += lpSum(qDE_k[o,c,k] for k in comp[c]) == commandes[o]["DE"] * x[o,c]
                else:
                    prob += lpSum(qDG_k[o,c,k] for k in comp[c]) >= (commandes[o]["DG"] + commandes[o]["TDGMin"]) * x[o,c]
                    prob += lpSum(qDG_k[o,c,k] for k in comp[c]) <= (commandes[o]["DG"] + commandes[o]["TDGMax"]) * x[o,c]
                    prob += lpSum(qDE_k[o,c,k] for k in comp[c]) >= (commandes[o]["DE"] + commandes[o]["TDEMin"]) * x[o,c]
                    prob += lpSum(qDE_k[o,c,k] for k in comp[c]) <= (commandes[o]["DE"] + commandes[o]["TDEMax"]) * x[o,c]

        # 6.2 Compartiment unique & liaison
        for c in C:
            for k in comp[c]:
                prob += lpSum(yDG[o,c,k] + yDE[o,c,k] for o in O) <= 1
                cap = camions[c]["Compartiment"][k]
                for o in O:
                    prob += yDG[o,c,k] <= x[o,c]
                    prob += yDE[o,c,k] <= x[o,c]
                    prob += qDG_k[o,c,k] == cap * yDG[o,c,k]
                    prob += qDE_k[o,c,k] == cap * yDE[o,c,k]

        # 6.3 Compatibilités
        for o in O:
            for c in C:
                cond = (camions[c]["solo"] != commandes[o]["solo"] or
                        (commandes[o]["Pompe"] and not camions[c]["Pompe"]) or
                        camions[c]["Prive"] != commandes[o]["Prive"])
                if cond:
                    prob += x[o,c] == 0

        # 6.4 Activation du camion
        for c in C:
            prob += lpSum(x[o,c] for o in O) <= len(O) * u[c]
            prob += lpSum(x[o,c] for o in O) >= u[c]
            prob += lpSum(qDG_k[o,c,k] + qDE_k[o,c,k] for o in O for k in comp[c]) == sum(camions[c]["Compartiment"]) * u[c]

        # 6.5 Routage + 6.6 MTZ

        # 6.5 Routage + MTZ, avec dépôt par camion
        for c in C:
            depot = camions[c]["depot"]
            prob += lpSum(z[c, depot, j] for j in O) == u[c]
            for o in O:
                prob += lpSum(z[c, i, o] for i in P if i!=o) == x[o,c]
                prob += lpSum(z[c, o, j] for j in P if j!=o) == x[o,c]
            prob += lpSum(z[c, i, depot] for i in O) == u[c]
            # MTZ...
            for o1 in O:
                prob += t[c,o1] <= len(O)*x[o1,c]
                for o2 in O:
                    if o1!=o2:
                        prob += t[c,o1] - t[c,o2] + len(O)*z[c,o1,o2] <= len(O)-1

        # 6.7 Contraintes d’équité kilométrique
        for c in C:
            prob += new_km[c] == lpSum(
                distances_sym[(i,j)]["distance_km"] * z[c,i,j]
                for (i,j) in A if (i,j) in distances_sym
            )
            prob += bal_j1[c]  >= km_j1[c]  - new_km[c]
            prob += bal_j1[c]  >= new_km[c] - km_j1[c]
            prob += bal_30j[c] >= km_30j[c] - new_km[c]
            prob += bal_30j[c] >= new_km[c] - km_30j[c]

        # === 7. Résolution et post-traitement ===
        prob.solve(PULP_CBC_CMD(msg=False))

        # === 7. Construction des DataFrames et affichage ===

        # 7.1 Dictionnaire symétrique distances
        distances_sym = distances_json.copy()
        for (i,j), vals in list(distances_json.items()):
            distances_sym[(j,i)] = vals.copy()

        # 2) Pour chaque camion, on somme sur tous les arcs utilisés par z[c,i,j]
        df_summary = pd.DataFrame([{
            "Camion": c,
            "DG_livré_total": sum(value(qDG_k[o,c,k]) for o in O for k in comp[c]),
            "DE_livré_total": sum(value(qDE_k[o,c,k]) for o in O for k in comp[c]),
            "Tonnage_total":   sum(value(qDG_k[o,c,k]) + value(qDE_k[o,c,k])
                                 for o in O for k in comp[c]),
            "Distance_totale_km": sum(
                value(z[c,i,j]) * distances_sym[(i,j)]["distance_km"]
                for (i,j) in A if (i,j) in distances_sym
            ),
            "Temps_total_min": sum(
                value(z[c,i,j]) * distances_sym[(i,j)]["duration_min"]
                for (i,j) in A if (i,j) in distances_sym
            )
        } for c in C])

        # 3) Ajouter la ligne Total
        totaux = {"Camion": "Total"}
        for col in df_summary.columns:
            if col != "Camion":
                totaux[col] = df_summary[col].sum()
        df_summary = pd.concat([df_summary, pd.DataFrame([totaux])], ignore_index=True)

        # 7.3 Remplissage des camions
        df_fill = pd.DataFrame([{
            "Camion": c,
            "Capacité_totale": sum(camions[c]["Compartiment"]),
            "Tonnage_livré": sum(value(qDG_k[o,c,k]) + value(qDE_k[o,c,k]) for o in O for k in comp[c]),
            "Rempli_100%": "Oui" if value(u[c])==1 else "—"
        } for c in C])

        # 7.4 Détails par camion & compartiment
        rows = []
        for c in C:
            for k in comp[c]:
                used = False
                for o in O:
                    dg = value(qDG_k[o,c,k]); de = value(qDE_k[o,c,k])
                    if dg+de > 0:
                        rows.append({
                            "Camion": c,
                            "Compartiment": k,
                            "Capacité": camions[c]["Compartiment"][k],
                            "Commande": o, "DG": f"{dg:.1f}", "DE": f"{de:.1f}"
                        })
                        used = True
                if not used:
                    rows.append({
                        "Camion": c,
                        "Compartiment": k,
                        "Capacité": camions[c]["Compartiment"][k],
                        "Commande": "—", "DG": "—", "DE": "—"
                    })
        df_details = pd.DataFrame(rows)

        # 7.5 Statut des livraisons
        df_livraisons = pd.DataFrame([{
            "Commande": o,
            "Camion": next((c for c in C if value(x[o,c])==1), None),
            "Status": "Livrée" if any(value(x[o,c])==1 for c in C) else "Non livrée"
        } for o in O])

        # 7.6 Contrôle quantités vs tolérances
        rows = []
        for o in O:
            dg_tot = sum(value(qDG_k[o,c,k]) for c in C for k in comp[c])
            de_tot = sum(value(qDE_k[o,c,k]) for c in C for k in comp[c])
            dg_min = commandes[o]["DG"] + commandes[o]["TDGMin"]
            dg_max = commandes[o]["DG"] + commandes[o]["TDGMax"]
            de_min = commandes[o]["DE"] + commandes[o]["TDEMin"]
            de_max = commandes[o]["DE"] + commandes[o]["TDEMax"]
            rows.append({
                "Commande": o,
                "DG livré": f"{dg_tot:.2f}", "DG min": f"{dg_min:.1f}", "DG max": f"{dg_max:.1f}",
                "DE livré": f"{de_tot:.2f}", "DE min": f"{de_min:.1f}", "DE max": f"{de_max:.1f}"
            })
        df_ctrl = pd.DataFrame(rows)

        # 7.7 Statut des véhicules
        df_vehicules = pd.DataFrame([{
            "Camion": c,
            "Statut": "Sorti" if value(u[c])==1 else "Non sorti"
        } for c in C])

        # # Affichage
        # print("=== 1. Résumé par Camion ===")
        # print(df_summary.to_string(index=False))
        # print("\n=== 2. Remplissage des Camions ===")
        # print(df_fill.to_string(index=False))
        # print("\n=== 3. Détails par Camion & Compartiment ===")
        # for idx, c in enumerate(C):
        #     if idx > 0: print("-"*60)
        #     print(f"\nCamion {c}")
        #     print(df_details[df_details["Camion"]==c][["Compartiment","Capacité","Commande","DG","DE"]].to_string(index=False))
        # print("\n=== 4. Statut des Livraisons ===")
        # print(df_livraisons.to_string(index=False))
        # print("\n=== 5. Contrôle Quantités vs Tolérances ===")
        # print(df_ctrl.to_string(index=False))
        # print("\n=== 6. Statut des Véhicules ===")
        # print(df_vehicules.to_string(index=False))

        # Commandes avec/sans tolérance
        commandes_avec_tolerance = []
        commandes_sans_tolerance = []
        for o in O:
            dg_tot = sum(value(qDG_k[o,c,k]) for c in C for k in comp[c])
            de_tot = sum(value(qDE_k[o,c,k]) for c in C for k in comp[c])
            if any(value(x[o,c])==1 for c in C):
                if dg_tot == commandes[o]["DG"] and de_tot == commandes[o]["DE"]:
                    commandes_sans_tolerance.append(o)
                else:
                    commandes_avec_tolerance.append(o)

        # print("\n=== Commandes ayant utilisé les tolérances ===")
        # for cmd in commandes_avec_tolerance:
        #     print(f"- Commande {cmd}")
        # print("\n=== Commandes n’ayant pas utilisé les tolérances ===")
        # for cmd in commandes_sans_tolerance:
        #     print(f"- Commande {cmd}")

        # print("Affectation terminée avec succès !")
        # print(f"Temps d'exécution total : {time.time() - start_time:.2f} secondes.")
        # print("Fin du script.")
        # print("==="*20)
        # Résumé JSON pour affichage dans Odoo
        result_summary = {
            "resumé_camions": df_summary.to_dict(orient="records"),
            "remplissage": df_fill.to_dict(orient="records"),
            "détails_compartiments": df_details.to_dict(orient="records"),
            "livraisons": df_livraisons.to_dict(orient="records"),
            "contrôle_tolérances": df_ctrl.to_dict(orient="records"),
            "statut_vehicules": df_vehicules.to_dict(orient="records"),
            "commandes_avec_tolerance": commandes_avec_tolerance,
            "commandes_sans_tolerance": commandes_sans_tolerance,
            "temps_execution_sec": round(time.time() - start_time, 2),
        }

        # Sauvegarde dans le champ `result_output`
        self.historique_id.result_output = json.dumps(result_summary, indent=2, ensure_ascii=False)


        # === GÉNÉRATION AUTOMATIQUE DES LIVRAISONS ===
        picking_model = self.env['stock.picking']
        voyage_model = self.env['stock.voyage']
        product_obj = self.env['product.product']
        vehicle_obj = self.env['fleet.vehicle']
        location_stock = self.env.ref('stock.stock_location_stock')
        location_customer = self.env.ref('stock.stock_location_customers')
        
        product_dg = product_obj.search([('name', 'ilike', 'gasoil')], limit=1)
        product_de = product_obj.search([('name', 'ilike', 'ssp')], limit=1)
        
        # Récupération des résultats d’optimisation
        livraisons = result_summary.get("livraisons", [])
        compartiments = result_summary.get("détails_compartiments", [])
        
        # Regrouper les compartiments par (camion, commande)
        from collections import defaultdict
        cam_com_dict = defaultdict(list)
        for line in compartiments:
            if line['Commande'] != "—":
                cam_com_dict[(line['Camion'], line['Commande'])].append(line)
        
        # Créer un voyage par camion
        voyages_par_camion = {}
        for livraison in livraisons:
            camion_str = livraison.get("Camion")
            if livraison["Status"] == "Livrée" and camion_str and camion_str not in voyages_par_camion:
                camion_obj = vehicle_obj.search([('license_plate', '=', camion_str)], limit=1)
                if not camion_obj:
                    continue  # ou raise ValidationError("Camion non trouvé")
                depot_name = camions_json.get(camion_str, {}).get("depot", "").upper().strip()
                depot_obj = self.env['stock.warehouse'].search([('name', 'ilike', depot_name)], limit=1)
                voyages_par_camion[camion_str] = voyage_model.create({
                    "name": f"Voyage - {camion_str}",
                    "camion_id": camion_obj.id,
                    #additional
                    #"date_confirmation": fields.Datetime.now(),
                    "depot_chargement_id": depot_obj.id if depot_obj else None,  # ✅ lié au camion
                    #"date_voyage": fields.Datetime.now(),
                    "date_voyage": self.env.context.get('date_voyage_fectif') or fields.Date.today(),

                    #"date_chargement": fields.Datetime.now(),
                })
        
        # Créer un picking + stock.moves pour chaque livraison
        for livraison in livraisons:
            if livraison['Status'] == 'Livrée' and livraison['Camion']:
                camion_str = livraison['Camion']
                camion_obj = vehicle_obj.search([('license_plate', '=', camion_str)], limit=1)
                if not camion_obj:
                    continue
                
                commande_id = livraison['Commande']
                commande = self.env['sale.order'].browse(int(commande_id))
                if not commande.exists():
                    continue
                
                # Création du picking lié à un voyage
                picking = picking_model.create({
                    'partner_id': commande.partner_id.id,
                    'origin': commande.name,
                    'location_id': location_stock.id,
                    'location_dest_id': location_customer.id,
                    'picking_type_id': self.env['stock.picking.type'].search([('code','=','outgoing')], limit=1).id,
                    'scheduled_date': fields.Datetime.now(),
                    'camion_name': camion_str,  # tu peux garder ça si tu veux redondance lisible
                    'voyage_id': voyages_par_camion[camion_str].id,
                })
        
                # Création des stock.moves pour ce picking
                moves_vals = []
                for compartiment in cam_com_dict.get((camion_str, commande_id), []):
                    for prod_type in ['DG', 'DE']:
                        qty = compartiment[prod_type]
                        if qty == '—' or float(qty) == 0.0:
                            continue
                        moves_vals.append((0, 0, {
                            'name': product_dg.name if prod_type == 'DG' else product_de.name,
                            'product_id': product_dg.id if prod_type == 'DG' else product_de.id,
                            'product_uom': product_dg.uom_id.id if prod_type == 'DG' else product_de.uom_id.id,
                            'product_uom_qty': float(qty),
                            'location_id': location_stock.id,
                            'location_dest_id': location_customer.id,
                            'compartiment_index': compartiment['Compartiment'],
                          #  'voyage_id': voyages_par_camion[camion_str].id,
                        }))
        
                # Associer les moves au picking
                picking.move_ids_without_package = moves_vals
        
        # Afficher notification Odoo
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Optimisation terminée',
                'message': 'Les résultats ont été enregistrés et les livraisons générées.',
                'type': 'success',
                'sticky': False,
            }
        }
        