{
    'name': 'Contact System',
    'version': '0.1',
    'license': 'LGPL-3',
    'author': 'Yassir',
    'website': 'www.Contact.com',
    'summary': 'Odoo 17 Development',
    'depends': ['contacts', 'base'],
    'sequence':-1000, 
    'data': [
        'views/contact.xml',
        "security/security.xml"
    ],
    'images': ['static/description/icon.png'],
    'installable': True,
    'application': False,

      
}