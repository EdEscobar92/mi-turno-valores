"""Convierte los PDF oficiales de 'Servicios vigentes' de la Supervigilancia en el archivo empresas.csv de la app.
Uso:  python convertir_listado.py AAAA-MM-DD listado1.pdf [listado2.pdf ...]
(AAAA-MM-DD es la fecha del listado)
Guarda solo: NIT, razon social, departamento, ciudad y fecha de la resolucion de la licencia.
La app calcula el vencimiento (fecha de resolucion + 10 anios) y dice si esta activa, por vencer o vencida.
Requiere:  pip install pdfplumber
"""
import csv, os, re, sys, unicodedata
from collections import Counter
import pdfplumber

def limpio(t):
    return re.sub(r'\s+', ' ', t or '').strip()

def sin_acentos(t):
    return ''.join(c for c in unicodedata.normalize('NFD', t) if unicodedata.category(c) != 'Mn').upper()

def columnas(fila):
    enc = [sin_acentos(limpio(c)) for c in fila]
    if not (any(c == 'NIT' for c in enc) and any('RAZON' in c for c in enc)):
        return None
    m = {}
    for i, c in enumerate(enc):
        if c == 'NIT': m.setdefault('nit', i)
        elif 'RAZON' in c: m.setdefault('razon', i)
        elif 'DEPARTAMENTO' in c: m.setdefault('depto', i)
        elif 'CIUDAD' in c: m.setdefault('ciudad', i)
        elif 'FECHA' in c: m.setdefault('fecha', i)
    return m if {'nit', 'razon', 'fecha'} <= set(m) else None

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
                        g = lambda c: limpio(fila[idx[c]]) if c in idx and idx[c] < len(fila) else ''
                        nit = re.sub(r'\D', '', g('nit'))
                        if not nit or not g('razon'):
                            continue
                        f = re.search(r'(\d{1,2})/(\d{1,2})/(\d{4})', g('fecha'))
                        fecha = f'{int(f[1]):02d}/{int(f[2]):02d}/{f[3]}' if f else ''
                        if not fecha:
                            sin_fecha += 1
                        reg = [nit, g('razon').replace(';', ','), g('depto').replace(';', ','), g('ciudad').replace(';', ','), fecha]
                        # una empresa tiene varias sedes: una fila por empresa, departamento y ciudad
                        clave = (nit, sin_acentos(reg[2]), sin_acentos(reg[3]))
                        if clave not in filas or (fecha and not filas[clave][4]):
                            filas[clave] = reg
    # errores de digitacion del PDF: ciudades escritas como departamento y departamentos escritos de varias formas
    CIUDAD_A_DEPTO = {'BUCARAMANGA': 'SANTANDER', 'CUCUTA': 'NORTE DE SANTANDER', 'NEIVA': 'HUILA', 'PASTO': 'NARIÑO',
                      'PEREIRA': 'RISARALDA', 'RIOHACHA': 'LA GUAJIRA'}
    DEPTO_CANONICO = {'GUAJIRA': 'LA GUAJIRA', 'VALLE': 'VALLE DEL CAUCA', 'INSULAR': 'SAN ANDRÉS Y PROVIDENCIA',
                      'SAN ANDRES Y PROVIDENCIA': 'SAN ANDRÉS Y PROVIDENCIA', 'SAN ANDRES ISLAS': 'SAN ANDRÉS Y PROVIDENCIA',
                      'ARCHIPIELAGO DE SAN ANDRES': 'SAN ANDRÉS Y PROVIDENCIA'}
    for r in filas.values():
        k = sin_acentos(r[2])
        if k in CIUDAD_A_DEPTO:
            if not r[3] or sin_acentos(r[3]) == sin_acentos(CIUDAD_A_DEPTO[k]):
                r[3] = r[2].title() if not r[3] else r[3]
            r[2] = CIUDAD_A_DEPTO[k]
        elif k in DEPTO_CANONICO:
            r[2] = DEPTO_CANONICO[k]
    # filas sin ubicacion ni fecha son restos de una celda partida entre paginas: se quitan si la empresa aparece completa en otra fila
    completas = {r[0] for r in filas.values() if r[2] or r[3] or r[4]}
    for k in [k for k, r in filas.items() if not (r[2] or r[3] or r[4]) and r[0] in completas]:
        del filas[k]
    # el PDF escribe un mismo departamento de varias formas (ATLANTICO / ATLÁNTICO): se deja la forma con acento
    formas = {}
    for r in filas.values():
        k = sin_acentos(r[2])
        if k and (k not in formas or (formas[k] == sin_acentos(formas[k]) and r[2] != sin_acentos(r[2]))):
            formas[k] = r[2]
    for r in filas.values():
        r[2] = formas.get(sin_acentos(r[2]), r[2])
    destino = os.environ.get('SALIDA') or os.path.join('assets', 'normas', 'empresas.csv')
    if os.path.dirname(destino):
        os.makedirs(os.path.dirname(destino), exist_ok=True)
    datos = sorted(filas.values(), key=lambda r: (r[2], r[1], r[3]))
    with open(destino, 'w', encoding='utf-8', newline='') as f:
        f.write(f'#corte={corte}\n')
        w = csv.writer(f, delimiter=';', lineterminator='\n')
        w.writerow(['nit', 'razon', 'depto', 'ciudad', 'fecha'])
        w.writerows(datos)
    print(f'{len(datos)} sedes de {len({r[0] for r in datos})} empresas guardadas en {destino}')
    print(f'Filas sin fecha de resolucion: {sin_fecha}')
    print('Departamentos:', len({r[2] for r in datos}))
    print('Revise las primeras filas:')
    for r in datos[:5]:
        print('  ', r)

main()
