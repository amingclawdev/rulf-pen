def run(inputs, materials):
    p = inputs['packet']
    c = {'limit': 3, 'rank': ['tail', 'turns', 'effort', 'index']}
    chosen = -1
    best = []
    for x in p['eligible']:
        by = {'index':x[0],'turns':-x[1],'tail':-x[2],'effort':x[3]}
        rank = []
        for item in c['rank']:
            rank.append(by[item])
        if chosen==-1 or rank<best:
            chosen = x[0]
            best = rank
    return {'report':{'plan':p['plan'],'index':chosen,'limit':c['limit']}}
