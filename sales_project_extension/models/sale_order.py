# reng27/spee/spee-8ffee7c820a07b68813d282e5beb280f0b74d0cc/sales_project_extension/models/sale_order.py

import logging
from odoo import models, fields, api

_logger = logging.getLogger(__name__)

class SaleOrder(models.Model):
    _inherit = 'sale.order'

    def action_confirm(self):
        """
        Override action_confirm dengan tujuan HANYA untuk menambahkan material ke task.
        """
        _logger.info("--- Memulai override action_confirm untuk mapping material ---")
        
        # Panggil fungsi konfirmasi standar Odoo TERLEBIH DAHULU.
        # Biarkan Odoo membuat project dan task secara otomatis sesuai pengaturan produk.
        res = super(SaleOrder, self).action_confirm()
        _logger.info("--- Konfirmasi standar (super) selesai. Project & Task seharusnya sudah dibuat. ---")

        # Loop melalui SO yang baru dikonfirmasi untuk memproses material
        for order in self:
            order.refresh() # Pastikan kita mendapatkan data terbaru (termasuk task_id di order lines)
            
            if not order.tasks_ids:
                _logger.info("Tidak ada task yang dibuat untuk SO %s, proses material dilewati.", order.name)
                continue

            _logger.info("Memproses material untuk SO %s. Ditemukan %s tasks.", order.name, len(order.tasks_ids))

            task_materials_map = {}
            current_task_id = False
            # Loop melalui baris SO untuk memetakan material ke task
            for line in order.order_line:
                # Jika baris ini adalah service dan menghasilkan task, catat ID task-nya.
                if line.is_service and line.task_id:
                    _logger.info("Baris service ditemukan. Mencatat Task ID: %s (%s)", line.task_id.id, line.task_id.name)
                    current_task_id = line.task_id.id
                    if current_task_id not in task_materials_map:
                        task_materials_map[current_task_id] = []
                
                # Jika baris ini adalah produk/consumable, masukkan ke dalam task yang tercatat terakhir.
                elif current_task_id and line.product_id.type in ['product', 'consu']:
                    material_vals = (0, 0, {
                        'product_id': line.product_id.id,
                        'quantity': line.product_uom_qty,
                    })
                    _logger.info("Baris material ditemukan, ditambahkan ke antrian untuk Task ID %s", current_task_id)
                    task_materials_map[current_task_id].append(material_vals)

            # Tulis data material ke masing-masing task.
            for task_id, materials in task_materials_map.items():
                if materials:
                    _logger.info("Menulis %s baris material ke Task ID %s", len(materials), task_id)
                    self.env['project.task'].browse(task_id).write({
                        'material_line_ids': materials
                    })
        
        _logger.info("--- Selesai override action_confirm ---")
        return res


class SaleOrderLine(models.Model):
    # Tidak ada perubahan di class ini, tetap sama.
    _inherit = 'sale.order.line'

    parent_task_id = fields.Many2one(
        'project.task',
        string='Parent Task',
        help="Opsional: Pilih parent task untuk task yang akan dibuat oleh baris ini."
    )

    # Override ini tetap dipertahankan agar parent_task_id berfungsi
    def _timesheet_create_task_prepare_values(self, project):
        values = super()._timesheet_create_task_prepare_values(project)
        if self.parent_task_id:
            values['parent_id'] = self.parent_task_id.id
        return values