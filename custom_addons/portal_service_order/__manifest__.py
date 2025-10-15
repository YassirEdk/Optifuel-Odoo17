{
    'name': 'Service Order Portal',
    'version': '0.1',
    'license': 'LGPL-3',
    'author': 'yassir',
    'website': 'www.yourwebsite.com',
    'summary': 'Service Order Portal for Customers',
    'depends': ['contacts', 'base', 'portal', 'product', 'website','sale'],
    'sequence': -1000,
    'data': [
        'security/ir.model.access.csv',
        'views/portal_service_order_view.xml',
        'views/templates.xml',
    ],
    'assets': {
        'web.assets_frontend': [
            'portal_service_order/static/src/css/style.css',
        ],
    },
    'installable': True,
    'application': True,
}