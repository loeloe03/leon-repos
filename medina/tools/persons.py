"""De personages: lichaam, pose, gewichten. Alles in meters, geposeerd in ontspannen stand (= bindpose)."""
import numpy as np
from scipy.spatial.transform import Rotation as Ro
import human as H, marco
import eyes

DEF = {
    'marco': None, 'hendrik': None, 'leon': None, 'justin': None,      # echte vrienden: eigen module met body()
    # verzonnen mensen
    'hassan': dict(gender='male', age={'young': .25, 'old': .75}, race={'caucasian': .62, 'african': .38}, muscle=-.1, weight=.42, height=-.12,
                   extra={'nose/nose-hump-incr': .5, 'nose/nose-scale-depth-incr': .4, 'nose/nose-scale-vert-incr': .3, 'head/head-fat-incr': .35, 'head/head-oval': .3, 'eyebrows/eyebrows-trans-down': .3, 'chin/chin-prominent-incr': .2, 'mouth/mouth-angles-up': .4, 'ears/@-ear-scale-incr': .3}),
    'omar': dict(gender='male', age={'young': .8, 'old': .2}, race={'caucasian': .55, 'african': .45}, muscle=0, weight=-.1, height=.05,
                 extra={'nose/nose-scale-depth-incr': .3, 'head/head-rectangular': .4, 'cheek/@-cheek-bones-incr': .4, 'eyebrows/eyebrows-trans-down': .2}),
    'fatima': dict(gender='female', age={'young': .6, 'old': .4}, race={'caucasian': .65, 'african': .35}, muscle=-.3, weight=.2, height=-.05,
                   extra={'nose/nose-scale-depth-incr': .2, 'head/head-oval': .5}),
}


class Person:
    def __init__(s, name, base=None):
        s.name = name; b = s.b = base or H.Base(); s.v = v = marco.body(b) if name == 'marco' else __import__(name).body(b) if DEF[name] is None else eyes.reshape(b, H.morph(b, **DEF[name]), eyes.MILD)
        s.v = v = H.relax_hands(b, v)
        if DEF[name] is not None: b._scale = np.ones((len(v), 1))
        s.j = H.joints(b, v); s.W = b.W; s.body = b.groups == 'body'; s.bF = b.fv[s.body]; s.g = v[:13380, 1].min()
        s.R = H.relax_pose(s.j, spread=12 if name != 'hassan' else 15); s.M = s.mats(1.0); s.J = (H.pose_mats(s.j, s.R)[1] - [0, s.g, 0])/10
        s.V = s.pose(s.v, s.W, s.M)                                 # hele basismesh in bindpose (m)
        s.H = s.V[:13380, 1].max()

    def mats(s, t):
        R = {k: Ro.from_rotvec(Ro.from_matrix(r).as_rotvec()*t).as_matrix() for k, r in s.R.items()}; return H.pose_mats(s.j, R)[0]

    def pose(s, v, W, M=None): return (H.skin(v, W, s.M if M is None else M) - [0, s.g, 0])/10

    def back(s, V): return V*10 + [0, s.g, 0]                      # meters (rust) -> dm

    def rest(s): return (s.v - [0, s.g, 0])/10

    def jr(s): return (s.j - [0, s.g, 0])/10
