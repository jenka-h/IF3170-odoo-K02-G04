def migrate(cr, version):
    if not version:
        return
    cr.execute("""
        SELECT s.id
          FROM ir_model_fields_selection s
          JOIN ir_model_fields f ON f.id = s.field_id
         WHERE f.model = 'rbl.pesanan' AND f.name = 'channel'
    """)
    ids = [row[0] for row in cr.fetchall()]
    if ids:
        cr.execute(
            "DELETE FROM ir_model_data WHERE model='ir.model.fields.selection' AND res_id=ANY(%s)",
            (ids,),
        )
        cr.execute("DELETE FROM ir_model_fields_selection WHERE id=ANY(%s)", (ids,))
