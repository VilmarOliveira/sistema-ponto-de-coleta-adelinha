"""Read-only package catalog shared by all status filters."""
import re
from package_alerts import group

LABELS = {'all': 'Todos', 'waiting': 'Aguardando retirada', 'unnotified': 'Aguardando aviso',
          'today': 'Vencem hoje', 'late': 'Atrasados',
          'expired': 'Prazo de 10 dias encerrado', 'picked': 'Retirados'}


def catalog(connection, columns, today, kind, query, page):
    if kind not in LABELS or page < 1:
        raise ValueError('Filtro ou página inválidos.')
    conditions, params = [], []
    if query:
        escaped = query.lower().replace('!', '!!').replace('%', '!%').replace('_', '!_')
        pattern = '%' + escaped + '%'
        conditions.append("(LOWER(c.name) LIKE ? ESCAPE '!' OR LOWER(p.tracking) LIKE ? ESCAPE '!' OR LOWER(p.public_id) LIKE ? ESCAPE '!' OR LOWER(c.public_id) LIKE ? ESCAPE '!' OR c.cpf=?)")
        params += [pattern] * 4 + [re.sub(r'\D', '', query) or query]
    where = ' WHERE ' + ' AND '.join(conditions) if conditions else ''
    rows = [dict(row) for row in connection.execute(
        f'SELECT {columns},c.name client_name,c.phone FROM packages p JOIN clients c ON c.id=p.client_id{where} ORDER BY p.created_at DESC,p.id DESC', params).fetchall()]
    buckets = group(rows, today)
    labels = {row['id']: key for key, values in buckets.items() for row in values}
    for row in rows:
        row['catalog_kind'] = labels.get(row['id'], {'retirado': 'picked', 'aguardando_aviso': 'unnotified'}.get(row['status'], 'waiting'))
    by_id = {row['id']: row for row in rows}
    buckets = {key: [by_id[row['id']] for row in values] for key, values in buckets.items()}
    selections = {'all': rows, 'waiting': [r for r in rows if r['status']=='aguardando_retirada'],
                  'unnotified': [r for r in rows if r['status']=='aguardando_aviso'],
                  'picked': [r for r in rows if r['status']=='retirado'], **buckets}
    counts = {key: len(values) for key, values in selections.items()}
    selected = selections[kind]
    pages = max(1, (len(selected) + 24) // 25)
    return rows, selected[(page-1)*25:page*25], counts, pages
