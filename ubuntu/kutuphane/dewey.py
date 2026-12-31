"""Dewey ana sınıfları. Kaydın özgün değerini değiştirmeden gruplar."""
import json, re
from pathlib import Path

CLASSES = tuple(json.loads(Path(__file__).with_suffix('.json').read_text(encoding='utf8')))
EMPTY = 'Kategorisiz'

def main_class(value):
    from kutuphane.database.search import search_key
    raw = str(value or '').strip()
    code = re.match(r'^([0-9])[0-9]{2}(?=$|[.,\s–—-])', raw)
    if code:
        return CLASSES[int(code[1])]
    if raw:
        norm = lambda s: re.sub('[^a-z0-9]', '', search_key(s))
        for label in CLASSES:
            if norm(label[6:]) == norm(raw):
                return label
    return EMPTY
