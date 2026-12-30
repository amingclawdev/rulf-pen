def run(inputs, materials):
    p = inputs['packet']
    c = {'delay': 4, 'first': [[-3, 0, 0], [3, 0, 0], [4, 0, 0], [0, 0, 2], [0, 0, -2], [2, 4, 8], [1, 4, 8], [0, 0, 8], [0, 0, -8], [-3, 0, -6], [3, 0, 6], [0, 4, -8], [0, 4, 8], [-16, 0, 0], [3, 4, -4], [-3, 4, 4]], 'pulses': [8, -8, 4, -4], 'regular': {'catch': [[-3, 0, 0], [3, 0, 0], [4, 0, 0], [-16, 0, 0], [0, 0, 8], [0, 0, -8], [1, 4, 8], [2, 4, 8], [0, 4, 8], [0, 4, -8], [0, 9, 8], [0, 9, -8], [3, 0, 6], [-3, 0, -6], [3, 0, -6], [-3, 0, 6], [4, 8, 8], [-4, 8, -8]], 'jitter': 4, 'offsets': [-1, 1, -2, 2, -3, 3, -4, 4, -5, 5, -6, 6, -7, 7, -8, 8, -9, 9, -10, 10, -11, 11, -12, 12, -13, 13, -14, 14, -15, 15, -16, 16, -17, 17, -18, 18, -19, 19, -20, 20, -21, 21, -22, 22, -23, 23, 24], 'pulses': [4, -4, 8, -8], 'spin': [[3, 0, 0], [-3, 0, 0], [0, 0, 2], [0, 0, -2], [1, 0, 0], [-1, 0, 0], [4, 0, 0], [0, 6, 2], [0, 6, -2], [3, 4, 4], [-3, 4, -4], [3, 4, -4], [-3, 4, 4], [0, 4, -8], [0, 4, 8], [3, 8, 6], [-3, 8, -6], [8, 0, 0]]}}
    menu = []
    base = c['regular']
    if p['mode'] != 'keep':
        first = c['first'] if p['mode']=='slow' else base[p['mode']]
        pulses = c['pulses'] if p['mode']=='slow' else base['pulses']
        lag = c['delay'] if p['mode']=='slow' else base['jitter']
        for a in first:
            if a not in menu:
                menu.append(a)
        for s in base['offsets']:
            a = [s,0,0]
            if a not in menu:
                menu.append(a)
        for pulse in pulses:
            for s in base['offsets']:
                a = [s,lag,pulse]
                if a not in menu:
                    menu.append(a)
    return {'report': {'menu':menu}}
