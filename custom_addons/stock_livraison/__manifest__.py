{
    'name': 'Optifuel System',
    'author': 'Yassir',
    'website': 'www.optifuel.com',
    'summary': 'Odoo 16 Development on Optifuel',
    'depends': ['crm','sale_crm','account','sale','base','purchase','stock', 'fleet'],
    'data': [
        'security/ir.model.access.csv',
        'views/voyage.xml',
        'views/stock_picking.xml',
    ]
      
}