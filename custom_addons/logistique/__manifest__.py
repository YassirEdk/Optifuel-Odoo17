{
    'name': 'Awka Logistique',
    'version': '1.0',
    'category': 'Operations/Logistique',
    'summary': 'Regroupe Commandes et Camions sous Logistique',
    'author': 'Yassir',
    'depends': [
        'sale',
        'sales',
        'fleet',
        'stock_livraison',
    ],
    'data': [
        'security/ir.model.access.csv',
        'views/logistique_actions.xml',
        'views/export_affectation_views.xml',
        'views/logistique_menu.xml',
        'views/export_historique_views.xml',
        'views/distance_matrix_views.xml',
        'views/stock_voyage_views.xml'
    ],
    'installable': True,
    'application': False
}
