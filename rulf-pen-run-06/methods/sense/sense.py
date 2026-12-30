def run(inputs, materials):
    p = inputs['packet']
    c = {'below': 240, 'budget': 160, 'last': 144}
    mode = 'keep'
    depth = 0
    if p['changes'] < 12:
        if p['floor'] >= 1:
            mode = 'catch' if p['tick'] < 144 else 'spin'
            depth = 195 if p['floor'] <= 200 else 160
        elif p['changes'] == 0 and p['tick'] <= c['last'] and p['turns'] < c['below']:
            mode = 'slow'
            depth = c['budget']
    return {'report': {'mode':mode,'depth':depth}}
