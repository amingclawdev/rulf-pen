def run(inputs, materials):
    p = inputs['packet']
    c = {'budget': 288, 'cuts': [12, 15, 10, 17, 19], 'pulses': [0, 4, -4], 'shifts': [2, -2, -4, -7, 4, 1, -3, 3, 7, -10, 10, -14], 'width': 4}
    plan = []
    if p['active']==1:
        for shift in c['shifts']:
            for cut in c['cuts']:
                for a in p['rows'][:c['width']]:
                    if cut*4<a[1] and (a[4]==0 or cut>=a[3]+6):
                        for pulse in c['pulses']:
                            plan.append([a[0],cut,shift,pulse])
                            if len(plan)==c['budget']:
                                return {'report':{'plan':plan,'tests':p['tests']}}
    return {'report':{'plan':plan,'tests':p['tests'] if p['active']==1 else []}}
