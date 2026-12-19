"""Convierte los PDF oficiales de 'Servicios vigentes' de la Supervigilancia en assets/normas/empresas.csv
Uso:  python convertir_listado.py AAAA-MM-DD listado1.pdf [listado2.pdf ...]
(AAAA-MM-DD es la fecha de publicacion que aparece junto al PDF en supervigilancia.gov.co)
Requiere:  pip install pdfplumber
"""
import csv, os, re, sys
import pdfplumber

def limpio(t):
    return re.sub(r'\s+', ' ', t or '').strip()

def fechas(t):
    return re.findall(r'\d{1,2}/\d{1,2}/\d{4}', t or '')

CAMPOS = {'nit': ['NIT'], 'razon': ['RAZON', 'RAZÓN'], 'tipo': ['TIPO'], 'depto': ['DEPARTAMENTO'],
          'ciudad': ['CIUDAD'], 'vence': ['VENC'], 'estado': ['ESTADO']}

def columnas(fila):
    enc = [limpio(c).upper() for c in fila]
    if not (any('NIT' in c for c in enc) and any(('RAZON' in c or 'RAZÓN' in c) for c in enc)):
        return None
    m = {}
    for campo, claves in CAMPOS.items():
        for i, c in enumerate(enc):
            if any(k in c for k in claves):
                m[campo] = i
                break
    return m if {'nit', 'razon'} <= set(m) else None

def main():
    if len(sys.argv) < 3 or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', sys.argv[1]):
        sys.exit(__doc__)
    corte, pdfs = sys.argv[1], sys.argv[2:]
    filas, idx, sin_fecha = {}, None, 0
    for ruta in pdfs:
        with pdfplumber.open(ruta) as pdf:
            for pagina in pdf.pages:
                for tabla in pagina.extract_tables():
                    for fila in tabla:
                        nuevo = columnas(fila)
                        if nuevo:
                            idx = nuevo
                            continue
                        if not idx:
                            continue
                        def g(c):
                            i = idx.get(c)
                            return limpio(fila[i]) if i is not None and i < len(fila) else ''
                        nit = re.sub(r'\D', '', g('nit'))
                        if not nit or not g('razon'):
                            continue
                        ds = fechas(g('vence')) or fechas(g('estado'))
                        vence = ''
                        if ds:
                            d, m, a = ds[-1].split('/')
                            vence = f'{int(d):02d}/{int(m):02d}/{a}'
                        else:
                            sin_fecha += 1
                        txt = (g('estado') + ' ' + g('vence')).upper()
                        estado = 'VENCIDA' if 'VENCID' in txt else 'VIGENTE' if 'VIGENTE' in txt else ''
                        reg = [nit, g('razon').replace(';', ','), g('tipo').replace(';', ','),
                               g('depto').replace(';', ','), g('ciudad').replace(';', ','), vence, estado]
                        clave = (nit, reg[3].upper())
                        ant = filas.get(clave)
                        # una empresa tiene muchas sedes: se deja una fila por empresa y departamento
                        if not ant or (vence[6:] + vence[3:5] + vence[:2]) > (ant[5][6:] + ant[5][3:5] + ant[5][:2]):
                            filas[clave] = reg
    destino = os.environ.get('SALIDA') or os.path.join('assets', 'normas', 'empresas.csv')
    if os.path.dirname(destino):
        os.makedirs(os.path.dirname(destino), exist_ok=True)
    with open(destino, 'w', encoding='utf-8', newline='') as f:
        f.write(f'#corte={corte}\n')
        w = csv.writer(f, delimiter=';', lineterminator='\n')
        w.writerow(['nit', 'razon', 'tipo', 'depto', 'ciudad', 'vence', 'estado'])
        w.writerows(sorted(filas.values(), key=lambda r: (r[3], r[1])))
    print(f'{len(filas)} empresas guardadas en {destino}')
    print(f'Filas sin fecha de vencimiento: {sin_fecha}')
    print('Revise las primeras filas:')
    for r in list(sorted(filas.values(), key=lambda r: (r[3], r[1])))[:5]:
        print('  ', r)

main()
