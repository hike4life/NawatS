import unicodedata

def normalize(value):
    return ' '.join(unicodedata.normalize('NFKC',str(value or '')).casefold().split())

def resolve(product,catalog):
    explicit=product.get('coffee_catalog_key')
    if explicit:
        return explicit if explicit in catalog else None
    matches=[k for k in catalog if normalize(k)==normalize(product.get('name'))]
    return matches[0] if len(matches)==1 else None

def verified_roast(product,profile,catalog):
    key=resolve(product,catalog)
    return bool(key and normalize(key)==normalize(profile.get('coffee')))
