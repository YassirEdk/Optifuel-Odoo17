{
    'name': 'Optifuel System sales',
    'author': 'Yassir',
    'website': 'www.optifuel.com',
    'summary': 'Odoo 17 Development on Optifuel',
    'depends': [
        'crm',
        'sale_crm',
        'account',
        'sale',
        'base',
        'purchase',
        'contact',
    ],
    'data': [
        'views/sale.xml',
        'views/sale_order_form.xml',
    ],
    'assets': {
        'web.assets_backend': [
            # include your image in backend assets
            'sales/static/src/img/1f69b.png',
        ],
    },
    'installable': True,
    'application': False,
    'license': 'LGPL-3',
}
