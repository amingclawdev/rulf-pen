def run(inputs, materials):
    p = inputs['packet']
    c = {'minstep': 104}
    rows = []
    if p['tick']==0 and p['mode']=='catch' and 1<=p['floor']<=192 and p['applied']==-1 and p['valid']==0 and p['attempts']==195:
        for a in p['rows']:
            if a[1]>c['minstep']:
                rows.append(a)
    return {'report':{'active':int(bool(rows)),'rows':rows,'tests':p['tests'] if rows else []}}
