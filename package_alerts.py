"""Shared date buckets for the dashboard counters and their filtered pages."""
from datetime import datetime, timedelta
from core import TZ

LABELS={'today':'Vencem hoje','late':'Atrasados','expired':'Prazo de 10 dias encerrado'}


def group(packages,today):
    result={key:[] for key in LABELS}
    for package in packages:
        if package['status']!='aguardando_retirada' or not package['notified_at']:continue
        try:
            stamp=datetime.fromisoformat(package['notified_at'])
            if stamp.tzinfo is None:stamp=stamp.replace(tzinfo=TZ)
            notified=stamp.astimezone(TZ).date()
        except (ValueError,TypeError):continue
        day=(today-notified).days+1
        key='today' if day==4 else 'late' if 5<=day<=10 else 'expired' if day>=11 else None
        if key:
            result[key].append({**dict(package),'deadline':(notified+timedelta(days=3)).strftime('%d/%m/%Y')})
    return result
