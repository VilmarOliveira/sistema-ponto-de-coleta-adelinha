"""Public, read-only package estimate using the operational classification rules."""
from decimal import Decimal, InvalidOperation
import re
from flask import Blueprint, jsonify, render_template, request
import core

FIELDS=('length','width','height','weight')


def estimate(values):
    numbers={}
    for field in FIELDS:
        raw=str(values.get(field,'')).strip()
        if len(raw)>20 or not re.fullmatch(r'[0-9]+(?:[.,][0-9]+)?',raw):
            raise ValueError('Preencha as três medidas e o peso com números maiores que zero. Use centímetros e quilos.')
        try:value=Decimal(raw.replace(',','.'))
        except InvalidOperation:raise ValueError('Confira as medidas e o peso informados.')
        if not value.is_finite() or value<=0:
            raise ValueError('Todas as medidas e o peso devem ser maiores que zero.')
        numbers[field]=value
    total=numbers['length']+numbers['width']+numbers['height']
    display=lambda value:format(value.normalize(),'f').replace('.',',')
    try:
        category,price=core.classify_package(numbers['width'],numbers['height'],numbers['length'],numbers['weight'])
    except ValueError:
        return dict(status='declined',message=f"Fora dos limites: este pacote não pode ser recebido. A soma máxima é {core.LARGE_PACKAGE_MAX_SUM} cm e o peso máximo é {core.LARGE_PACKAGE_MAX_WEIGHT} kg.\nSoma informada: {display(total)} cm · Peso: {display(numbers['weight'])} kg.")
    return dict(status='accepted',category=category,price=price,
        message=f"Pacote {category} · Valor avulso: R$ {price:.2f}".replace('.',',')+f"\nSoma das medidas: {display(total)} cm · Peso: {display(numbers['weight'])} kg.")


def install(app):
    bp=Blueprint('package_simulator',__name__)

    @bp.get('/simulador-pacote')
    def calculate():
        inputs={key:request.args.get(key,'')[:100] for key in FIELDS}
        result=None
        if any(key in request.args for key in FIELDS):
            try:result=estimate(inputs)
            except ValueError as error:result=dict(status='invalid',message=str(error))
        if request.accept_mimetypes.best=='application/json':
            if result is None:result=dict(status='invalid',message='Informe as medidas e o peso do pacote embalado.')
            response=jsonify(result)
            response.status_code=400 if result['status']=='invalid' else 200
        else:
            response=app.make_response(render_template('package_simulator.html',simulation_inputs=inputs,simulation_result=result))
        response.headers['Cache-Control']='no-store'
        return response

    app.register_blueprint(bp)
