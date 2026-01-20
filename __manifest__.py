{
    'name': 'Inventory Import',
    'version': '1.0',
    'depends': ['base', 'stock'],
    'data': [
        'security/ir.model.access.csv',
        'views/inventory_imported_views.xml',

    ],
    'installable': True,
    'application': True,
    'category': 'Inventory',
}