def run(inputs, materials):
    p = inputs['packet']
    c = {'gain': 500, 'limit': 3, 'protect': 1850, 'rank': ['reserve', 'tail', 'turns', 'effort', 'height', 'index']}
    slow = p['mode']=='slow'
    lim = c['limit'] if slow else 4
    rank = c['rank'] if slow else ['reserve','tail','turns','effort','height','index']
    old = p['original']
    protect = old['grade']==2 or (old['grade']==1 and old['turns'] >= c['protect'])
    best = []
    chosen = -1
    for a in p['options']:
        gain = old['grade'] != 1 or a['turns'] >= old['turns'] + c['gain']
        if not slow or (not protect and a['grade']==2 and gain):
            key = [-a['grade']]
            for k in rank:
                x = a[k]
                key.append(x if k in ['index','effort'] else -x)
            if chosen < 0 or key < best:
                best = key
                chosen = a['index']
    return {'report': {'limit':lim,'index':chosen}}
