def run(inputs, materials):
    p = inputs['packet']
    c = {'pace': 2100, 'tail_pace': 1200}
    grade = 0
    if p['touch'] and p['floor'] < 1:
        grade = 1
        n = p['horizon']
        short = n if n < 150 else 150
        pace = c['pace'] if p['mode']=='slow' else 2000
        tail = c['tail_pace'] if p['mode']=='slow' else 1200
        enough = p['turns'] * 300 >= pace * n and p['tail'] * 150 >= tail * short
        if n < 144 or (enough and p['reserve'] != 0 and p['height'] >= 0):
            grade = 2
    return {'report': {'grade':grade}}
