"""Opt-in, metre-space debris mechanics shared by 2D and 3D renderers.

Y is up. This service owns no camera, hit coordinate, damage or score. It solves
oriented boxes against a game-provided ground surface, not body/body or wall
collisions. Games start it only after their protected shot window has closed.
"""
from dataclasses import dataclass, field
from typing import Callable
import math
import numpy as np

def _cross(a,b):
    return np.array((a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]))


def rotation_matrix(quaternion):
    w,x,y,z=np.asarray(quaternion,dtype=float)
    return np.array(((1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)),
                     (2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)),
                     (2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y))))

def rotation_quaternion(matrix):
    """Unit quaternion from a proper 3x3 rotation, for settled prop poses."""
    r=np.asarray(matrix,dtype=float);trace=float(np.trace(r))
    if trace>0:
        s=math.sqrt(trace+1.)*2;q=np.array((s/4,(r[2,1]-r[1,2])/s,(r[0,2]-r[2,0])/s,(r[1,0]-r[0,1])/s))
    else:
        i=int(np.argmax(np.diag(r)));j=(i+1)%3;k=(i+2)%3;s=math.sqrt(max(0.,1+r[i,i]-r[j,j]-r[k,k]))*2
        q=np.zeros(4);q[0]=(r[k,j]-r[j,k])/s;q[i+1]=s/4;q[j+1]=(r[j,i]+r[i,j])/s;q[k+1]=(r[k,i]+r[i,k])/s
    return q/np.linalg.norm(q)

def quaternion_product(a,b):
    w,x,y,z=a;v,i,j,k=b
    return np.array((w*v-x*i-y*j-z*k,w*i+x*v+y*k-z*j,w*j-x*k+y*v+z*i,w*k+x*j-y*i+z*v))

def support_points(points):
    """Bounded actual mesh vertices for floor contact, not empty box corners."""
    points=np.unique(np.asarray(points,dtype=float),axis=0)
    if len(points)<=64:return points
    directions=np.array([(x,y,z) for x in (-2,-1,0,1,2) for y in (-2,-1,0,1,2) for z in (-2,-1,0,1,2) if x or y or z],float)
    directions/=np.linalg.norm(directions,axis=1)[:,None]
    selected=np.unique(np.argmax(points@directions.T,axis=0))
    if len(selected)>64:
        axes=np.unique(np.r_[np.argmin(points,axis=0),np.argmax(points,axis=0)])
        other=np.setdiff1d(selected,axes);remaining=64-len(axes)
        selected=np.r_[axes,other[np.linspace(0,len(other)-1,remaining).astype(int)]]
    return points[selected]


@dataclass
class DebrisBody:
    body_id: str
    position: np.ndarray
    half_extents: np.ndarray
    velocity: np.ndarray = field(default_factory=lambda:np.zeros(3))
    angular_velocity: np.ndarray = field(default_factory=lambda:np.zeros(3))
    orientation: np.ndarray = field(default_factory=lambda:np.array((1.,0.,0.,0.)))
    mass: float = .1
    restitution: float = .08
    friction: float = .65
    sleeping: bool = False
    metadata: dict = field(default_factory=dict)
    contact_points: np.ndarray | None = None
    _quiet_time: float = field(default=0.,init=False)

    def __post_init__(self):
        for name,length in (('position',3),('half_extents',3),('velocity',3),('angular_velocity',3),('orientation',4)):
            a=np.asarray(getattr(self,name),dtype=float).copy()
            if a.shape!=(length,) or not np.isfinite(a).all():raise ValueError(name+' must be finite')
            setattr(self,name,a)
        if np.any(self.half_extents<=0) or not math.isfinite(self.mass) or self.mass<=0:raise ValueError('positive extents and mass required')
        n=np.linalg.norm(self.orientation)
        if n<1.e-9:raise ValueError('nonzero quaternion required')
        self.orientation/=n
        self.restitution=float(np.clip(self.restitution,0.,.8));self.friction=max(0.,float(self.friction))
        self._local_corners=np.array([(x,y,z) for x in (-1,1) for y in (-1,1) for z in (-1,1)])*self.half_extents
        if self.contact_points is not None:
            self.set_contact_points(self.contact_points)
        h=self.half_extents
        self._inverse_inertia=3./(self.mass*np.array((h[1]**2+h[2]**2,h[0]**2+h[2]**2,h[0]**2+h[1]**2)))

    def set_contact_points(self,points):
        points=np.asarray(points,dtype=float)
        if points.ndim!=2 or points.shape[1]!=3 or not len(points) or not np.isfinite(points).all():raise ValueError('finite mesh contact points required')
        self.contact_points=support_points(points);self._local_corners=self.contact_points

    def corners(self):
        return self._local_corners@rotation_matrix(self.orientation).T+self.position

    def matrix(self):
        m=np.eye(4);m[:3,:3]=rotation_matrix(self.orientation);m[:3,3]=self.position
        return m


class DebrisPhysics:
    """Bounded fixed-step ground/contact simulation; one world per game scene."""
    def __init__(self,ground_height:Callable[[float,float],float]|None=None,*,step=1/120,max_bodies=512,gravity=9.81,time_scale=1.,surface_height=None,surface_heights=None,settle_after_s=3.,force_sleep_after_s=5.):
        if not math.isfinite(step) or step<=0:raise ValueError('positive step required')
        if not math.isfinite(gravity) or gravity<0 or not math.isfinite(time_scale) or time_scale<=0:raise ValueError('finite gravity and positive time scale required')
        self.ground_height=ground_height or (lambda x,z:0.)
        self.surface_height=surface_height
        # Optional batch form of surface_height(x,z,ceiling) -> heights for arrays;
        # it must return exactly the same values, it only removes per-point overhead.
        self.surface_heights=surface_heights if surface_height else None
        # Thin shards can chatter forever on a narrow support edge (window sill). After
        # settle_after_s of simulated time a body is damped hard, after force_sleep_after_s it
        # sleeps, so a reaction always completes (decorative motions get their own duration).
        self.settle_after_s=float(settle_after_s);self.force_sleep_after_s=float(force_sleep_after_s)
        self.gravity=float(gravity);self.time_scale=float(time_scale)
        self.step=float(step);self.max_bodies=int(max_bodies);self.bodies={}
        self._accumulator=0.;self.elapsed=0.;self.dropped_time=0.

    def add(self,body:DebrisBody):
        if body.body_id in self.bodies:raise ValueError('duplicate debris id: '+body.body_id)
        if len(self.bodies)>=self.max_bodies:raise OverflowError('debris budget exhausted')
        body._support_ceiling=float(body.corners()[:,1].min())+.02;body._born=self.elapsed
        self.bodies[body.body_id]=body;return body

    def remove_instance(self,instance_id):
        for key in [k for k,b in self.bodies.items() if b.metadata.get('instance_id')==instance_id]:del self.bodies[key]

    def update(self,dt):
        dt=float(dt)
        if not math.isfinite(dt) or dt<0:raise ValueError('finite nonnegative dt required')
        # A stalled renderer must not schedule unbounded physics on recovery.
        accepted=min(dt,.25);self.dropped_time+=dt-accepted;self._accumulator+=accepted*self.time_scale
        while self._accumulator+1.e-12>=self.step:
            if self.surface_heights:self._step_batched(self.step)
            else:
                for b in tuple(self.bodies.values()):
                    self._motion(b);self._settle(b,self.step)
                    if not b.sleeping:self._advance(b,self.step)
            self._accumulator-=self.step;self.elapsed+=self.step

    def _height(self,b,x,z,ceiling):
        if self.surface_height:return self.surface_height(x,z,min(ceiling,b._support_ceiling))
        return self.ground_height(x,z)

    def heights(self,b,points,ceiling):
        """Support heights below several world points of one body."""
        if self.surface_heights:return np.asarray(self.surface_heights(points[:,0],points[:,2],min(ceiling,b._support_ceiling)),dtype=float)
        return np.array([self._height(b,float(p[0]),float(p[2]),ceiling) for p in points])

    def wake_unsupported(self,tolerance=.01):
        """Surfaces changed (a support broke): sleeping bodies now hanging in the air fall again.
        The settle clock restarts so they fall naturally instead of being snapped down."""
        woke=0
        for b in self.bodies.values():
            if not b.sleeping:continue
            points=b.corners();gap=float((points[:,1]-self.heights(b,points,float(points[:,1].max())+.004)).min())
            if gap>tolerance:b.sleeping=False;b._quiet_time=0.;b._born=self.elapsed;woke+=1
        return woke

    def _motion(self,b):
        """Optional prop reactions; ground contacts still use the same solver."""
        motion=b.metadata.get('motion')
        if motion not in ('fish_flop','water_drop'):return
        age=self.elapsed-b.metadata.get('motion_started',0.)
        if motion=='fish_flop' and age>=8.:return
        if motion=='water_drop' and b.metadata.get('deformation_scale'):return
        points=b.corners();ceiling=float(points[:,1].max())+.004;gap=float((points[:,1]-self.heights(b,points,ceiling)).min())
        if gap>.012:return
        seed=sum(ord(c) for c in b.body_id)
        if motion=='fish_flop' and age<8. and self.elapsed>=b.metadata.get('next_flop',0.):
            strength=max(.15,1-age/8.)
            b.sleeping=False;b._quiet_time=0.
            b.velocity+=np.array((.06*math.sin(seed+age*7),.21,.035*math.cos(seed)))*strength
            b.angular_velocity+=np.array((2.5,1.,4.*math.cos(seed+age)))*strength
            b.metadata['next_flop']=self.elapsed+.32+(seed%13)*.017
        elif motion=='water_drop' and not b.metadata.get('deformation_scale'):
            stretch=np.array((2.8,.12,2.8));b.metadata['deformation_scale']=stretch.tolist()
            b.set_contact_points(b._local_corners*stretch)
            b.velocity*=.25;b.angular_velocity[:]=0.;b.restitution=0.

    def _settle(self,b,dt):
        if b.sleeping:return
        age=self.elapsed-getattr(b,'_born',self.elapsed)
        if b.metadata.get('motion')=='fish_flop':age-=8.5  # flops are a timed decoration
        if age<self.settle_after_s:return
        if age>=self.force_sleep_after_s:
            # Put it down on what is below it rather than freezing it in mid-bounce.
            points=b.corners();gap=float((points[:,1]-self.heights(b,points,float(points[:,1].max())+.004)).min())
            if gap>0:b.position[1]-=gap
            b.sleeping=True;b.velocity[:]=0.;b.angular_velocity[:]=0.;return
        b.velocity*=math.exp(-6.*dt);b.angular_velocity*=math.exp(-10.*dt)

    def _step_batched(self,dt):
        """Same step as motion+advance per body, with ONE support query.

        Bodies do not touch each other and surfaces only change in flush(), so
        integrating every awake body first and querying all their contact
        points at once gives bit-identical results to the per-body loop.
        """
        awake=[]
        for b in tuple(self.bodies.values()):
            self._motion(b);self._settle(b,dt)
            if not b.sleeping:awake.append(b)
        if not awake:return
        states=[self._integrate(b,dt) for b in awake]
        points=np.concatenate([s[2] for s in states])
        ceilings=np.concatenate([np.full(len(s[2]),min(s[3],b._support_ceiling)) for s,b in zip(states,awake)])
        heights=np.asarray(self.surface_heights(points[:,0],points[:,2],ceilings),dtype=float);start=0
        for b,(rot,inv_i,corners,_) in zip(awake,states):
            end=start+len(corners);self._contact(b,dt,rot,inv_i,corners,heights[start:end]);start=end

    def _advance(self,b,dt):
        rot,inv_i,corners,ceiling=self._integrate(b,dt)
        self._contact(b,dt,rot,inv_i,corners,np.array([self._height(b,float(p[0]),float(p[2]),ceiling) for p in corners]))

    def _integrate(self,b,dt):
        ceiling=float(b.corners()[:,1].max())+.004
        b.velocity[1]-=self.gravity*dt;b.velocity*=math.exp(-.12*dt)
        b.angular_velocity*=math.exp(-.6*dt)
        b.position+=b.velocity*dt
        w,x,y,z=b.orientation;ax,ay,az=b.angular_velocity
        b.orientation+=.5*dt*np.array((-ax*x-ay*y-az*z,ax*w+ay*z-az*y,-ax*z+ay*w+az*x,ax*y-ay*x+az*w))
        b.orientation/=np.linalg.norm(b.orientation)
        rot=rotation_matrix(b.orientation)
        inv_i=(rot*b._inverse_inertia)@rot.T
        corners=b._local_corners@rot.T+b.position
        return rot,inv_i,corners,ceiling

    def _contact(self,b,dt,rot,inv_i,corners,heights):
        gaps=corners[:,1]-heights;touch=float(gaps.min())<.002
        if touch:
            # Correct the actual rotated support, never just the body's origin.
            penetration=max(0.,-float(gaps.min()))
            b.position[1]+=penetration+.00005
            contacts=np.flatnonzero(gaps<.004)
            if len(contacts)>4:
                # All mesh points still determine penetration/support. Four
                # well-spaced real contacts suffice for the impulse manifold;
                # dense coplanar shard meshes must not multiply solver work.
                footprint=corners[contacts][:,(0,2)]
                selected=[int(np.argmin(gaps[contacts]))]
                distances=np.full(len(contacts),np.inf)
                for _ in range(3):
                    delta=footprint-footprint[selected[-1]]
                    distances=np.minimum(distances,np.sum(delta*delta,axis=1))
                    distances[selected]=-1.
                    selected.append(int(np.argmax(distances)))
                contacts=contacts[selected]
            inverse_mass=1/b.mass
            # Tiny vector allocations dominated dense shard contacts. Keep the
            # sequential impulse equations in scalar locals, then write back.
            arms=(b._local_corners[contacts]@rot.T).tolist()
            i00,i01,i02,i10,i11,i12,i20,i21,i22=inv_i.ravel().tolist()
            v0,v1,v2=b.velocity.tolist();w0,w1,w2=b.angular_velocity.tolist()
            for _ in range(2):
                for rx,ry,rz in arms:
                    p0=v0+w1*rz-w2*ry
                    vn=v1+w2*rx-w0*rz
                    p2=v2+w0*ry-w1*rx
                    if vn>=0:continue
                    if b.metadata.get('restorable'):b.metadata['contact_impact_speed']=max(b.metadata.get('contact_impact_speed',0.),-vn)
                    q0=-rz*i00+rx*i02;q1=-rz*i10+rx*i12;q2=-rz*i20+rx*i22
                    effective=inverse_mass+q2*rx-q0*rz
                    bounce=b.restitution if vn<-.35 else 0.
                    impulse=-(1+bounce)*vn/max(effective,1.e-9)
                    v1+=impulse*inverse_mass
                    w0+=q0*impulse;w1+=q1*impulse;w2+=q2*impulse
                    speed=math.hypot(p0,p2)
                    if speed>1.e-8:
                        tx,tz=p0/speed,p2/speed
                        t0,t1,t2=ry*tz,rz*tx-rx*tz,-ry*tx
                        q0=i00*t0+i01*t1+i02*t2
                        q1=i10*t0+i11*t1+i12*t2
                        q2=i20*t0+i21*t1+i22*t2
                        denom=inverse_mass+t0*q0+t1*q1+t2*q2
                        friction=min(speed/max(denom,1.e-9),b.friction*impulse)
                        v0-=tx*friction*inverse_mass;v2-=tz*friction*inverse_mass
                        w0-=q0*friction;w1-=q1*friction;w2-=q2*friction
            b.velocity[:]=(v0,v1,v2);b.angular_velocity[:]=(w0,w1,w2)
            b.velocity*=math.exp(-3.*dt);b.angular_velocity*=math.exp(-12.*dt)
        local_spin=rot.T@b.angular_velocity
        # Thin shards have tiny inertia: angular-speed alone keeps them
        # chattering forever. Sleep below a sub-millimetre energy scale.
        energy_per_mass=.5*float(b.velocity@b.velocity)+.5*float(np.sum(local_spin**2/b._inverse_inertia))/b.mass
        quiet=touch and energy_per_mass<9.81*.0005
        b._quiet_time=b._quiet_time+dt if quiet else 0.
        if b._quiet_time>.35:
            b.sleeping=True;b.velocity[:]=0.;b.angular_velocity[:]=0.
