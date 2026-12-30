def run(inputs, materials):
    p = inputs['packet']
    c = {'minimum': 1050, 'pace': 2000}
    eligible = []
    for x in p['tests']:
        i = x[0]
        if 0<=i<len(p['plan']) and x[1]==-1 and x[2]==1 and x[3]>=c['pace'] and x[4]>=c['minimum'] and x[5]==1:
            a = p['plan'][i]
            eligible.append([i,x[3],x[4],10*abs(a[2])+abs(a[3])])
    return {'report':{'plan':p['plan'],'eligible':eligible}}
