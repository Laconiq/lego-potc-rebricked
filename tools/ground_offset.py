"""How high two zones place the same ground: ground_offset.py [zone box ...]

Each harbor zone's scene holds rough copies of its neighbors. Comparing the ground collision of zone A with the
copy another zone has of it (sampled every 0.1 on a grid, keeping the nearest surface) tells how much higher that zone
places A: a steady offset means the zone itself is too high or too low. Default: B and C against A's real ground.
"""
import sys, struct, statistics, os
sys.path.insert(0, os.path.dirname(__file__))
import guard; guard.limit()
import dat, seamless_patch as sp
def load(z):
    d=dat.load(f'levels/hub/hub_{z}/tech/hub_{z}_tech_terr.dno'); at,n=sp.ground(d); nf=struct.unpack_from('>I',d,at-12)[0]
    V=[struct.unpack_from('>3f',d,at+i*12) for i in range(n)]
    T=[]
    for i in range(nf):
        q=struct.unpack_from('>4H',d,at+n*12+i*10); p=[V[k] for k in q]
        for tri in ((p[0],p[1],p[2]),(p[0],p[2],p[3])):
            a,b,c=tri; ux,uz=b[0]-a[0],b[2]-a[2]; vx,vz=c[0]-a[0],c[2]-a[2]; den=ux*vz-uz*vx
            if abs(den)<1e-6: continue
            ny=(b[2]-a[2])*(c[0]-a[0])-(b[0]-a[0])*(c[2]-a[2])
            T.append((a,b,c,den))
    return T
def heights(T,x,z):
    out=[]
    for a,b,c,den in T:
        if x<min(a[0],b[0],c[0]) or x>max(a[0],b[0],c[0]) or z<min(a[2],b[2],c[2]) or z>max(a[2],b[2],c[2]): continue
        ux,uz=b[0]-a[0],b[2]-a[2]; vx,vz=c[0]-a[0],c[2]-a[2]; px,pz=x-a[0],z-a[2]
        s=(px*vz-pz*vx)/den; t=(ux*pz-uz*px)/den
        if s>=0 and t>=0 and s+t<=1: out.append(a[1]+s*(b[1]-a[1])+t*(c[1]-a[1]))
    return out


def offset(other, box, step=0.1, a=None):
    """Heights of other's ground minus A's, on A's real ground inside box (x0, x1, z0, z1)."""
    a = a or load('a'); o = load(other); d = []
    x = box[0]
    while x < box[1]:
        z = box[2]
        while z < box[3]:
            ha = [h for h in heights(a, x, z) if 0.2 < h < 2]; ho = [h for h in heights(o, x, z) if 0.2 < h < 2]
            if ha and ho: d.append(min(ho, key=lambda h: abs(h - max(ha))) - max(ha))
            z += step
        x += step
    return d


if __name__ == '__main__':
    a = load('a')
    for zone, box in (('b', (-13.0, -11, -6, 0)), ('c', (1.5, 3.2, -6, -1.5))):  # A's own ground next to each gate
        d = offset(zone, box, a=a)
        print(zone, len(d), 'median %.3f' % statistics.median(d), [round(q, 3) for q in statistics.quantiles(d, n=10)])
