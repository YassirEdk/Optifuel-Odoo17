from odoo import models, fields, api
from odoo.exceptions import ValidationError

class ServiceOrder(models.Model):
    _name = 'service.order'
    _description = 'Service Order'

    name = fields.Char(string='Order Reference', required=True, default='New')
    customer_id = fields.Many2one('res.partner', string='Customer', default=lambda self: self.env.user.partner_id)
    description = fields.Text(string='Service Description', required=False)
    preferred_date = fields.Date(string='Preferred Service Date')
    date_order = fields.Datetime(string='Order Date', default=fields.Datetime.now, readonly=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('confirmed', 'Confirmed'),
        ('done', 'Done'),
    ], string='Status', default='draft', readonly=True)
    product_ids = fields.Many2many('product.product', string='Products', domain="[('type', '=', 'product')]")
    prefere_pompe = fields.Boolean(related='customer_id.prefere_pompe', string='Préférence Pompe')
    solo = fields.Boolean(related='customer_id.solo', string='Solo')
    grand_camion = fields.Boolean(related='customer_id.grand_camion', string='Grand Camion')
    f_propre = fields.Boolean(related='customer_id.f_propre', string='Flotte Propre')
    priver = fields.Boolean(related='customer_id.priver', string='Privé')
    load_flexibility = fields.Boolean(related='customer_id.load_flexibility', string='Fléxibilité tonnage')

    @api.model
    def create(self, vals):
        if vals.get('name', 'New') == 'New':
            vals['name'] = self.env['ir.sequence'].next_by_code('service.order') or 'New'
        if 'customer_id' not in vals:
            vals['customer_id'] = self.env.user.partner_id.id
        return super(ServiceOrder, self).create(vals)

    def action_submit_order(self):
        if not self.product_ids:
            raise ValidationError("Please select at least one product.")
        self.write({'state': 'confirmed'})


    sale_order_id = fields.Many2one(
        "sale.order",
        string="Quotation",
        readonly=True,
        copy=False,
    )