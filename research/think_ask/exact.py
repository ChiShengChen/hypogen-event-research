"""Post-lock exact diagnostic. Enumerate observable centers and optimal continuation."""
from bench import *
def evaluate(c,q):
    if q<0: return terminal(c,())[0]
    p=L[q]@post(c,())
    return sum(z*dp(c,((q,b),),1)[0] for b,z in enumerate([1-p,p]))-.04
def exact():
    stats=[]
    for c in range(-13,14):
        mass=(abs(X.sum(1)-c)<=1).mean()/3
        one=dp(c,(),1)[1]
        value,two=dp(c,(),2)
        v=evaluate(c,one)
        assert abs(value-max(evaluate(c,q) for q in range(-1,12)))<1e-10
        g=terminal(c,())[0]<.8
        stats.append([c,mass,terminal(c,())[0],one,two,v,value,value-v,int(g),v+g*(value-v-.01),max(v,value-.01)])
    np.savetxt('centers.csv',stats,delimiter=',',header='center,mass,hit_or_abstain,myopic_q,full_q,myopic_value,full_before_compute,planning_gain,gate,proposed,perfect_gate',comments='',fmt='%.12g')
    a=np.array(stats)
    print(a[:,1]@a[:,5:],a[:,7].max())
if __name__=='__main__': exact()
