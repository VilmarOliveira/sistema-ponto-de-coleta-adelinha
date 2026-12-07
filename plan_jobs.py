"""Persistent Fast reconciliation and Gmail reminders. Never creates charges."""

from datetime import timedelta
from html import escape
from types import SimpleNamespace
from fastflow_gateway import Settings, GatewayError
import plan_service as service
import plan_routes


def reconcile(db, config, value, limit=12):
    app = SimpleNamespace(config=config)
    ready = Settings.from_config(config).ready
    count = 0
    pending = (
        db.execute(
            "SELECT * FROM plan_payment_events WHERE outcome='pending' ORDER BY id LIMIT ?",
            (min(limit, 4),),
        ).fetchall()
        if ready
        else []
    )
    for event in pending:
        try:
            data = plan_routes.gateway(app).get(event["transaction_id"])
            service.apply_transaction(db, event["order_id"], data, value)
            if event["event_type"] == "transaction.paid" and data["status"] != "paid":
                continue
            db.execute(
                "UPDATE plan_payment_events SET outcome='processed',processed_at=?,reason=NULL WHERE id=?",
                (service.iso(value), event["id"]),
            )
            db.commit()
            count += 1
        except GatewayError as error:
            db.rollback()
            db.execute(
                "UPDATE plan_payment_events SET reason=? WHERE id=?",
                (error.code, event["id"]),
            )
            if error.code in (
                "identity_mismatch",
                "amount_provider_mismatch",
                "duplicate_remote",
                "unknown_status",
            ):
                db.execute(
                    "UPDATE plan_cycles SET suspended=1,review_required=1 WHERE order_id=?",
                    (event["order_id"],),
                )
            db.commit()
    # Paid orders are also rechecked periodically to recover missed refunds.
    rows = (
        db.execute(
            """SELECT id FROM plan_orders WHERE
        (method!='administrative' AND state IN ('creating','uncertain','pending','approved','under_review','cancel_requested') AND (check_after IS NULL OR check_after<=?))
        OR (state IN ('paid','manual_approved','admin_cancelled') AND method!='administrative' AND (checked_at IS NULL OR checked_at<?))
        ORDER BY COALESCE(checked_at,''),created_at LIMIT ?""",
            (service.iso(value), service.iso(value - timedelta(hours=6)), limit),
        ).fetchall()
        if ready
        else []
    )
    for row in rows:
        count += int(plan_routes.refresh(db, app, row["id"], value))
    if ready:
        import pickup_payments

        pickup_payments.reconcile(db, app, value)
    for account in db.execute(
        "SELECT DISTINCT client_id FROM plan_cycles WHERE granted_at IS NULL AND suspended=0 AND starts_at<=? AND ends_at>?",
        (service.iso(value), service.iso(value)),
    ).fetchall():
        db.commit()
        db.begin_write()
        service.lock_account(db, account["client_id"], value)
        service.grant_due(db, account["client_id"], value)
        db.commit()
    return count



def renewed(db, row):
    return db.execute(
        "SELECT 1 FROM plan_cycles p JOIN plan_orders o ON o.id=p.order_id WHERE p.client_id=? AND p.starts_at>=? AND p.id!=? AND p.suspended=0 AND o.state IN ('paid','manual_approved')",
        (row["client_id"], row["ends_at"], row["id"]),
    ).fetchone()


def send_renewal_notice(db, config, value, send_email, cycle_id, *, hours=None, manual=False):
    """Claims deliveries under the account lock; ambiguous sends are never retried."""
    from uuid import uuid4
    from core import TZ
    import plan_pricing
    origin=(config.get("SITE_PUBLIC_ORIGIN") or Settings.from_config(config).origin).rstrip("/")
    if not origin:
        return False, "Endereço público do site não configurado."
    row=db.execute("SELECT p.*,c.name,c.email,c.active FROM plan_cycles p JOIN clients c ON c.id=p.client_id WHERE p.id=?",(cycle_id,)).fetchone()
    if not row:
        return False, "Ciclo não encontrado."
    db.commit()
    db.begin_write()
    service.lock_account(db,row['client_id'],value)
    row=db.execute("SELECT p.*,c.name,c.email,c.active FROM plan_cycles p JOIN clients c ON c.id=p.client_id WHERE p.id=?",(cycle_id,)).fetchone()
    if not row['active'] or not row['email'] or row['suspended'] or renewed(db,row):
        db.commit()
        return False, "Aviso não enviado: confira e-mail, situação do cliente e se o plano já foi renovado."
    if service.parse(row['starts_at'])>value:
        db.commit()
        return False, "O ciclo ainda não iniciou."
    if manual:
        recent=db.execute("SELECT 1 FROM plan_reminders WHERE cycle_id=? AND day LIKE 'manual:%' AND claimed_at>?",(cycle_id,service.iso(value-timedelta(minutes=10)))).fetchone()
        if recent:
            db.commit()
            return False, "Aguarde 10 minutos antes de enviar outro aviso manual."
        key='manual:'+str(uuid4())
    else:
        remaining=service.parse(row['ends_at'])-value
        actual=24 if timedelta(0)<remaining<=timedelta(hours=24) else 48 if timedelta(hours=24)<remaining<=timedelta(hours=48) else None
        if hours!=actual or actual is None:
            db.commit()
            return False, "Fora do horário do lembrete."
        # Respect claims made by the previous daily scheduler during this window.
        end=service.parse(row['ends_at'])
        legacy=db.execute("SELECT 1 FROM plan_reminders WHERE cycle_id=? AND day NOT LIKE 'auto-%' AND day NOT LIKE 'manual:%' AND claimed_at>=? AND claimed_at<? AND state IN ('claimed','sent','delivery_uncertain')",
            (cycle_id,service.iso(end-timedelta(hours=hours)),service.iso(end-timedelta(hours=24 if hours==48 else 0)))).fetchone()
        if legacy:
            db.commit()
            return False, "Este lembrete já foi processado pelo agendamento anterior."
        key='auto-'+str(hours)+'h'
    claim=db.execute("INSERT INTO plan_reminders(cycle_id,day,state,claimed_at) VALUES(?,?,'claimed',?) ON CONFLICT DO NOTHING RETURNING cycle_id",(cycle_id,key,service.iso(value))).fetchone()
    db.commit()
    if not claim:
        return False, "Este lembrete já foi processado."
    db.begin_write()
    service.lock_account(db,row['client_id'],value)
    row=db.execute("SELECT p.*,c.name,c.email,c.active FROM plan_cycles p JOIN clients c ON c.id=p.client_id WHERE p.id=?",(cycle_id,)).fetchone()
    if renewed(db,row) or row['suspended'] or not row['active'] or not row['email']:
        db.execute("UPDATE plan_reminders SET state='suppressed' WHERE cycle_id=? AND day=?",(cycle_id,key));db.commit()
        return False, "Aviso suprimido: o plano ou cadastro foi atualizado."
    price=plan_pricing.money(plan_pricing.current(db))
    deadline=service.parse(row['ends_at']).astimezone(TZ).strftime('%d/%m/%Y às %H:%M')
    link=origin+'/plano/assinar'
    subject=(f'Seu plano vence em até {hours} horas' if not manual else 'Renove seu Plano ME GUARDE Mais')
    body=f"Olá, {row['name']}!\n\nSeu Plano ME GUARDE Mais vence em {deadline} (horário de Brasília).\nRenovação: R$ {price} por ciclo mensal, com 10 créditos.\n\nRenovar meu plano: {link}\n\nEntre na sua conta para conferir o plano e gerar o Pix Fast. Os dias restantes serão preservados.\nSem débito automático. Excedentes e atraso são cobrados separadamente.\n\nPONTO DE COLETA ADELINHA"
    html=f'<div style="font-family:Arial,sans-serif;max-width:600px;margin:auto;line-height:1.6;color:#292929"><h1>{escape(subject)}</h1><p>Olá, {escape(row["name"])}!</p><p>Vencimento: <b>{deadline}</b> (horário de Brasília).</p><p>Renovação: <b>R$ {price}</b> por ciclo mensal, com 10 créditos.</p><p><a style="display:inline-block;padding:14px 22px;background:#e34a00;color:white;border-radius:12px" href="{escape(link,quote=True)}">Renovar meu plano</a></p><p>Entre na sua conta para conferir o plano e gerar o Pix Fast. Os dias restantes serão preservados.</p><p>Sem débito automático. Excedentes e atraso são cobrados separadamente.</p><p>PONTO DE COLETA ADELINHA</p></div>'
    try:
        ok,_=send_email(row['email'],subject,body,html_body=html)
    except Exception:
        ok=False
    db.execute("UPDATE plan_reminders SET state=?,sent_at=? WHERE cycle_id=? AND day=?",('sent' if ok else 'delivery_uncertain',service.iso(value) if ok else None,cycle_id,key))
    db.commit()
    return ok, ('Aviso de renovação enviado por e-mail.' if ok else 'Envio não confirmado. Confira o histórico antes de tentar novamente.')


def reminders(db, config, value, send_email):
    rows=db.execute("SELECT id,ends_at FROM plan_cycles WHERE suspended=0 AND starts_at<=? AND ends_at>?",(service.iso(value),service.iso(value))).fetchall()
    total=0
    for row in rows:
        remaining=service.parse(row['ends_at'])-value
        hours=24 if remaining<=timedelta(hours=24) else 48 if remaining<=timedelta(hours=48) else None
        if hours:
            ok,_=send_renewal_notice(db,config,value,send_email,row['id'],hours=hours)
            total+=int(ok)
    return total


def whatsapp_renewal_notice(db,config,value,cycle_id):
    import re
    from urllib.parse import urlencode
    import plan_pricing
    from core import TZ
    row=db.execute("SELECT p.*,c.name,c.phone,c.active FROM plan_cycles p JOIN clients c ON c.id=p.client_id WHERE p.id=?",(cycle_id,)).fetchone()
    if not row or not row['active'] or row['suspended'] or renewed(db,row) or service.parse(row['starts_at'])>value:
        raise ValueError('Confira a situação do cliente e se o plano já foi renovado.')
    number=re.sub(r'\D','',row['phone'] or '')
    if len(number) in (10,11):number='55'+number
    if len(number) not in (12,13) or not number.startswith('55'):
        raise ValueError('Confira o WhatsApp cadastrado para este cliente.')
    origin=(config.get('SITE_PUBLIC_ORIGIN') or Settings.from_config(config).origin).rstrip('/')
    if not origin:raise ValueError('Endereço público do site não configurado.')
    end=service.parse(row['ends_at']).astimezone(TZ).strftime('%d/%m/%Y às %H:%M')
    price=plan_pricing.money(plan_pricing.current(db))
    text=f"Olá, {row['name']}! Seu Plano ME GUARDE Mais tem vencimento em {end}.\n\nRenovação: R$ {price} por ciclo mensal, com 10 créditos.\nRenovar meu plano: {origin}/plano/assinar\n\nEntre na sua conta para conferir o plano e gerar o Pix Fast. Os dias restantes serão preservados.\nSem débito automático. Excedentes e atraso são cobrados separadamente.\n\nPONTO DE COLETA ADELINHA"
    return 'https://wa.me/'+number+'?'+urlencode({'text':text})
