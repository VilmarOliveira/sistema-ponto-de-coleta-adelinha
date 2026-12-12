"""One presentation of persisted package dimensions, including pickup snapshots."""
from decimal import Decimal, InvalidOperation
from flask import g

FIELDS=('length','width','height','weight')
SELECT='pp.package_id,pp.package_width,pp.package_height,pp.package_length,pp.package_weight,p.width current_width,p.height current_height,p.length current_length,p.weight current_weight'


def value(number):
    try:
        parsed=Decimal(str(number))
        if not parsed.is_finite() or parsed<=0:return None
        return parsed
    except (InvalidOperation,ValueError,TypeError):return None


def format_number(number):
    return format(number.normalize(),'f').replace('.',',')


def summary(record):
    row=dict(record or {})
    category=row.get('snapshot_category') or row.get('package_category') or row.get('category') or 'Categoria não registrada'
    saved=[row.get('package_'+field) for field in FIELDS]
    historical=row.get('pickup_id') is not None or 'snapshot_category' in row
    source=''
    if any(number is not None for number in saved):numbers=[value(n) for n in saved]
    else:
        numbers=[value(row.get('current_'+field,row.get(field))) for field in FIELDS]
        if historical and any(n is not None for n in numbers):source=' (medidas do cadastro)'
    dimensions=numbers[:3];weight=numbers[3]
    measures=(' + '.join(format_number(n) for n in dimensions)+' = '+format_number(sum(dimensions))+' cm') if all(n is not None for n in dimensions) else 'Medidas não registradas'
    return category+' — '+measures+' — '+(format_number(weight)+' kg' if weight is not None else 'Peso não registrado')+source


def capture(db,pickup_id,package):
    db.execute('UPDATE pickup_packages SET package_width=?,package_height=?,package_length=?,package_weight=? WHERE pickup_id=? AND package_id=?',
        (package['width'],package['height'],package['length'],package['weight'],pickup_id,package['id']))


def pickup_records(db,ids,client_id=None):
    """Batch metadata for history and offline preparation, with explicit legacy source."""
    found=[]
    for offset in range(0,len(ids),400):
        group=ids[offset:offset+400];marks=','.join('?' for _ in group)
        owner=' AND pp.client_id=?' if client_id is not None else ''
        params=tuple(group)+((client_id,) if client_id is not None else ())
        found.extend(dict(row) for row in db.execute('SELECT pp.*,p.width current_width,p.height current_height,p.length current_length,p.weight current_weight,p.category FROM pickup_packages pp LEFT JOIN packages p ON p.id=pp.package_id WHERE pp.pickup_id IN ('+marks+')'+owner+' ORDER BY pp.pickup_id,pp.package_id',params).fetchall())
    return found


def install(app,db):
    def display(record):
        row=dict(record or {})
        if any(row.get('package_'+f) is not None for f in FIELDS):return summary(row)
        if all(row.get(f) is not None for f in FIELDS) and row.get('status')!='retirado':return summary(row)
        if any(row.get('current_'+f) is not None for f in FIELDS):return summary(row)
        ident=row.get('package_id',row.get('id'))
        if str(ident).isdigit():
            cache=getattr(g,'package_measures_cache',None)
            if cache is None:cache={};g.package_measures_cache=cache
            if ident not in cache:
                result=db().execute('SELECT p.category,p.width,p.height,p.length,p.weight,pp.pickup_id,pp.package_category,pp.package_width,pp.package_height,pp.package_length,pp.package_weight FROM packages p LEFT JOIN pickup_packages pp ON pp.package_id=p.id WHERE p.id=?',(ident,)).fetchone()
                cache[ident]=dict(result) if result else row
            return summary(cache[ident])
        return summary(row)
    app.jinja_env.globals['package_summary']=display
