from odoo import models, fields, _, api
from odoo.exceptions import UserError
import requests
import json

class InventoryImported(models.Model):
    _name = 'inventory.imported'
    _description = 'Imported Inventory'

    title = fields.Char()
    stats_json = fields.Text()
    item_count = fields.Integer()
    field_count = fields.Integer()
    user_count = fields.Integer()
    price_min = fields.Float()
    price_max = fields.Float()
    price_avg = fields.Float()
    description = fields.Char()
    link = fields.Char()
    token = fields.Char(string="API Token")
    inventory_id = fields.Integer(string="Inventory ID")

    field_ids = fields.One2many('inventory.field', 'inventory_id', string="Fields")
    trend_ids = fields.One2many('inventory.trend', 'inventory_id', string="Trends")

    def import_from_api(self):
        self.ensure_one() # Ensure the action runs on a single record
        if not self.token or not self.inventory_id:
            raise UserError(_("Missing token or inventory ID"))

        url = f"http://127.0.0.1:8000/inventory/{self.inventory_id}/stats.json?token={self.token}"
        
        try:
            # Added a timeout of 10 seconds to prevent worker hanging
            response = requests.get(url, timeout=10)
            response.raise_for_status() 
            data = response.json()
        except requests.exceptions.RequestException as e:
            raise UserError(_("API connection error: %s") % str(e))
        except ValueError:
            raise UserError(_("API did not return valid JSON"))

        # Prepare field data for batch creation
        field_commands = [(5, 0, 0)]  # (5, 0, 0) wipes existing linked records safely
        for field_name, field_info in data.get('frequentValues', {}).items():
            field_commands.append((0, 0, {
                'name': field_name,
                'type': 'string',
                'aggregated': f"Value: {field_info.get('value')} (Count: {field_info.get('count')})",
            }))

        # Prepare trend data for batch creation
        trend_commands = [(5, 0, 0)]
        trend_data = data.get('trend', {})
        avg_price_data = data.get('avgPriceTrend', {})
        
        for day, count in trend_data.items():
            trend_commands.append((0, 0, {
                'date': day,
                'count': count,
                'avg_price': avg_price_data.get(day, 0),
            }))

        # Update everything in ONE database transaction
        self.write({
            'stats_json': json.dumps(data, indent=4), # Pretty-print for the Text field
            'item_count': data.get('itemCount'),
            'field_count': data.get('field_count'), # Check if API is fieldCount or field_count
            'user_count': data.get('userCount'),
            'price_min': data.get('numericStats', {}).get('Price', {}).get('min', 0),
            'price_max': data.get('numericStats', {}).get('Price', {}).get('max', 0),
            'price_avg': data.get('numericStats', {}).get('Price', {}).get('avg', 0),
            'description': data.get('frequentValues', {}).get('Description', {}).get('value', ''),
            'link': data.get('frequentValues', {}).get('Link', {}).get('value', ''),
            'field_ids': field_commands,
            'trend_ids': trend_commands,
        })

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Import Successful'),
                'message': _('Stats imported for inventory %s') % self.inventory_id,
                'type': 'success',
                'sticky': False,
            }
        }

# DON'T FORGET TO DEFINE THE SUB-MODELS
class InventoryField(models.Model):
    _name = 'inventory.field'
    _description = 'Inventory Field Details'

    inventory_id = fields.Many2one('inventory.imported', ondelete='cascade')
    name = fields.Char(string="Name")
    type = fields.Char(string="Type")
    aggregated = fields.Char(string="Aggregated Data")

class InventoryTrend(models.Model):
    _name = 'inventory.trend'
    _description = 'Inventory Trend Details'

    inventory_id = fields.Many2one('inventory.imported', ondelete='cascade')
    date = fields.Char(string="Date") # or fields.Date if the API format allows
    count = fields.Integer(string="Count")
    avg_price = fields.Float(string="Average Price")