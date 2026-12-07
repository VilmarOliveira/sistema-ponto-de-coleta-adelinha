"""Canonical customer input; never rewrites signed historical records."""
import re

SMALL = {'de','da','do','das','dos','e'}
ACRONYMS = set('AC AL AP AM BA CE DF ES GO MA MT MS MG PA PB PR PE PI RJ RN RS RO RR SC SP SE TO BR CPF CNPJ RG CNH CEP KM LTDA ME EPP CD TV'.split())
WORDS = re.compile(r'https?://\S+|[\w.+-]+@[\w.-]+|[^\W_]+(?:[-/.][^\W_]+)*', re.UNICODE)
ADDRESS = {'residential_street','residential_district','residential_city','residential_complement','address'}
NAMES = {'name','receiver_name'}
NOTES = {'notes','payment_note','surcharge_reason','discount_reason'}


def compact(value):
    return re.sub(r'\s+', ' ', value or '').strip()


def protected(word):
    return ('://' in word or '@' in word or word.upper() in ACRONYMS
            or any(c.isdigit() for c in word) or len(word)==1)


def title(value):
    value=compact(value)
    def word(match):
        w=match.group()
        if match.start()>0 and w.lower() in SMALL:return w.lower()
        if protected(w) and len(w)>1:
            return w if '://' in w or '@' in w else w.upper()
        return w.lower().capitalize()
    return WORDS.sub(word,value)


def sentence(value):
    value=compact(value)
    def word(match):
        w=match.group()
        if protected(w) and len(w)>1:
            return w if '://' in w or '@' in w else w.upper()
        w=w.lower()
        return w.capitalize() if match.start()==0 or re.search(r'[.!?]\s+$',value[:match.start()]) else w
    return WORDS.sub(word,value)


def normalize(key,value):
    if key in NAMES:return compact(value).upper()
    if key=='email':return compact(value).lower()
    if key=='residential_state':return compact(value).upper()
    if key in ADDRESS:return title(value)
    if key in NOTES:return sentence(value)
    return value


def customer_data(data):
    return {k:normalize(k,v) if isinstance(v,str) else v for k,v in data.items()}
