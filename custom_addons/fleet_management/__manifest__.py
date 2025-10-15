{
    'name': 'FleetManagement',
    'version': '0.1',
    'license': 'LGPL-3',
    'author': 'Yassir',
    'website': 'www.Contact.com',
    'summary': 'Odoo 16 Development on Contact',
    'depends': ['contacts', 'base','fleet','stock'],
    'sequence':-1000, 
    'data': [
        'security/ir.model.access.csv',
        'views/fleet_kanban.xml',
        'views/fleet_form.xml',
        'data/cron.xml',
        
    ],
    'images': ['static/description/icon.png'],
    'installable': True,
    'application': False,

      
}