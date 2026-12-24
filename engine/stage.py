"""Shared stage for the cast: poses, skies, clouds, camera shake, timing helpers."""
import json, math, os
import numpy as np
from kit5 import *
from act import mirror
LEGS = dict(legR=(.05, .16, 0, .1, .3), legL=(.05, .16, 0, .1, .3))
P = dict(
 stand=dict(armR=(.45, .1, .35, .3, 0), armL=(.45, .1, .35, .3, 0), **LEGS),
 point=dict(armR=(2.55, .25, 2.75, .25, 0), armL=(.7, .1, -.5, .4, 0), chest=(.12, -.2), twist=(-.2,), **LEGS),
 chest=dict(armR=(.75, .3, -1.9, .9, 0), armL=(.75, .3, -1.9, .9, 0), chest=(0, -.25), **LEGS),
 beg=dict(armR=(.5, .75, 1.2, 1.1, 0), armL=(.5, .75, 1.2, 1.1, 0), chest=(0, .2), **LEGS),
 droop=dict(armR=(.12, .1, .05, .25, 0), armL=(.12, .1, .05, .25, 0), chest=(0, .5), **LEGS),
 calm=dict(armR=(.45, .3, -.7, .9, 0), armL=(.45, .3, -.7, .9, 0), **LEGS),
 halt=dict(armR=(1.3, .9, 2.6, .9, 1.5), armL=(.45, .3, -.7, .9, 0), chest=(0, -.12), **LEGS),
 rage=dict(armR=(.95, -.1, 2.2, .5, 0), armL=(.95, -.1, 2.2, .5, 0), chest=(0, .3), legR=(.05, .35, 0, .2, .4), legL=(.05, .35, 0, .2, .4)),
 cast_=dict(armR=(2.5, .35, 2.8, .4, 1.5), armL=(2.5, .35, 2.8, .4, 1.5), chest=(0, -.35), legR=(.05, .4, 0, .3, .4), legL=(.05, .4, 0, .3, .4)),
 rocket=dict(armR=(2.95, .1, 3.05, .1, 0), armL=(.8, 0, -.7, .4, 0), chest=(0, -.1), legR=(0, .07, -.15, .05, .1), legL=(.3, .07, -.5, .05, .1)),
 waveA=dict(armR=(2.2, .3, 3.3, .3, 0), armL=(.8, 0, -.7, .4, 0), **LEGS), waveB=dict(armR=(2.2, .3, 2.3, .3, 0), armL=(.8, 0, -.7, .4, 0), **LEGS),
 fold=dict(armR=(.55, .45, -1.5, 1.0, 0), armL=(.55, .45, -1.5, 1.0, 0), chest=(0, -.1), **LEGS),
 windup=dict(armR=(1.3, -.4, 1.6, .2, 0), armL=(1.3, .5, 1.6, .7, 0), chest=(0, -.15), legR=(-1.0, .1, -1.8, .1, 0), legL=(.05, .16, 0, .1, .2)),
 kick=dict(armR=(1.5, .3, 1.7, .3, 0), armL=(1.4, -.5, 1.6, -.3, 0), chest=(0, -.45), legR=(1.75, .05, 1.6, .05, 0), legL=(-.1, .16, -.1, .1, .2)),
 dust=dict(armR=(.5, .8, -.6, 1.2, 0), armL=(.5, .8, .9, 1.2, 0), **LEGS), dust2=dict(armR=(.5, .8, .9, 1.2, 0), armL=(.5, .8, -.6, 1.2, 0), **LEGS),
 inhale=dict(armR=(.9, -.4, .7, -.2, 0), armL=(.9, -.4, .7, -.2, 0), chest=(0, -.22), **LEGS),
 shout=dict(armR=(1.6, 1.0, 1.9, 1.2, 1.5), armL=(1.2, -.3, 1.0, -.2, 0), chest=(0, .5), legR=(.3, .3, 0, .2, .3), legL=(-.3, .3, -.3, .2, .3)),
 push=dict(armR=(1.8, .6, 2.6, .7, 1.5), armL=(1.8, .6, 2.6, .7, 1.5), chest=(0, -.3), **LEGS),
 stompup=dict(armR=(1.5, 0, 1.8, .3, 0), armL=(1.5, 0, 1.8, .3, 0), legR=(1.3, .1, .1, .1, 0), legL=(0, .15, 0, .1, .2)),
 star=dict(armR=(1.9, .5, 2.4, .5, .3), armL=(1.9, .1, 2.4, .3, -.3), legR=(.55, .35, 0, .35, .4), legL=(-.2, .35, -.75, .35, .3), chest=(0, -.3), twist=(.2,)),
 swim=dict(armR=(1.8, .8, 2.3, .95, .5), armL=(1.6, -.2, 1.7, -.2, -.3), legR=(-.15, .25, -.9, .2, .3), legL=(.55, .22, -.25, .18, .1), chest=(-.3, .25), twist=(.5,)),
 brace=dict(armR=(1.7, .9, 3.75, .83, .6), armL=(1.7, .9, 3.75, .83, .6), legR=(1.25, .15, -.46, .12, .1), legL=(1.0, .15, -.66, .12, .1), chest=(0, .8)),
 peek=dict(armR=(1.35, .66, 3.15, .6, .2), armL=(1.7, .87, 3.65, .81, .6), legR=(.7, .2, -.45, .17, .2), legL=(.5, .2, -.65, .16, .2), chest=(.2, .45), twist=(.25,)),
 hover=dict(armR=(1.5, .5, 2.0, .8, 1), armL=(1.5, .5, 2.0, .8, 1), legR=(.5, .3, -.4, .26, .4), legL=(.2, .27, -.65, .24, .4)),
 grab=dict(armR=(2.3, .7, 2.75, .75, .6), armL=(2.75, .35, 3.0, .45, .6), legR=(-.1, .23, -.73, .2, .26), legL=(0, .2, -.7, .18, .26), chest=(-.1, .3), twist=(.4,)),
 slump=dict(armR=(2.33, .27, 2.72, .25, 0), armL=(2.33, .27, 2.72, .25, 0), legR=(.35, .23, -.45, .18, .34), legL=(.19, .23, -.6, .18, .34), chest=(.1, .2)),
 shrug=dict(armR=(1.0, .58, 2.3, .85, 1.2), armL=(1.0, .58, 2.3, .85, 1.2), legR=(.55, .3, -.6, .24, .46), legL=(.3, .29, -.8, .24, .46), chest=(.2, -.15), twist=(-.2,)))
P['swimL'] = mirror(P['swim'])

P.update(
 welcome=dict(armR=(1.75, .3, 2.1, .4, 1.2), armL=(1.75, .3, 2.1, .4, 1.2), chest=(0, -.25), **LEGS),
 walkA=dict(armR=(1.7, .5, 2.1, .5, 1.2), armL=(1.7, .1, 2.1, .3, 1.2), legR=(.75, .08, .25, .06, .1), legL=(-.45, .08, -.95, .06, .1), chest=(.06, -.15)),
 nudge=dict(armR=(.45, .1, .35, .3, 0), armL=(1.15, .25, 1.7, .2, 0), chest=(-.12, 0), **LEGS),
 recoil=dict(armR=(.9, .6, 2.4, .7, .6), armL=(.9, .6, 2.4, .7, .6), chest=(.22, -.3), legR=(.1, .2, -.2, .15, .3), legL=(-.2, .2, -.5, .15, .3)),
 present=dict(armR=(.5, .2, .4, .4, 0), armL=(1.45, .5, 1.7, .7, 1.4), chest=(-.05, -.15), **LEGS),
 pray=dict(armR=(.45, .55, -2.3, .75, 0), armL=(.45, .55, -2.3, .75, 0), chest=(0, .22), **LEGS),
 crossed=dict(armR=(.45, .5, -1.35, .7, 0), armL=(.45, .5, -1.35, .7, 0), chest=(0, -.05), **LEGS),
 tap=dict(armR=(.45, .5, -1.35, .7, 0), armL=(.45, .5, -1.35, .7, 0), chest=(0, -.05), legR=(.35, .2, .12, .15, .5), legL=(.05, .16, 0, .1, .3)),
 yawn=dict(armR=(2.3, .1, 3.4, .1, 0), armL=(2.6, .1, 3.0, .2, 0), chest=(.15, -.3), **LEGS),
 holdup=dict(armR=(.6, .5, -.3, 1.1, 0), armL=(2.0, .35, 2.45, .3, 0), chest=(-.08, -.08), **LEGS),
 laughA=dict(armR=(.8, .5, -1.5, .9, 0), armL=(.8, .5, -1.5, .9, 0), chest=(0, .35), legR=(.8, .2, -.1, .15, .2), legL=(.8, .2, -.1, .15, .2)),
 laughB=dict(armR=(.95, .5, -1.3, 1.0, 0), armL=(.95, .5, -1.3, 1.0, 0), chest=(0, -.3), legR=(1.1, .2, .3, .15, .2), legL=(1.1, .2, .3, .15, .2)),
 sit=dict(armR=(.45, .4, .2, .9, 0), armL=(.45, .4, .2, .9, 0), legR=(1.3, .3, -.1, .1, .2), legL=(1.3, .3, -.1, .1, .2)),
 shy=dict(armR=(.35, .5, -.5, .8, 0), armL=(.35, .5, -.5, .8, 0), chest=(.18, .12), twist=(.25,), legR=(.05, .1, 0, .02, .1), legL=(.2, .12, -.25, .0, -.5)),
 tiptoe=dict(armR=(1.5, .1, 1.8, .1, .5), armL=(1.5, .1, 1.8, .1, .5), chest=(.12, .3), legR=(1.0, .15, -.4, .1, .2), legL=(0, .12, 0, .08, .2)),
 carry=dict(armR=(1.0, .6, 2.2, .6, 0), armL=(.6, .3, -.9, .8, 0), chest=(0, -.2), **LEGS),
 reachup=dict(armR=(1.9, .9, 2.4, .8, 0), armL=(1.7, 1.0, 2.2, .9, 0), chest=(0, -.2), legR=(.5, .3, .3, .2, .2), legL=(-.3, .3, -.4, .2, .3)),
 yank=dict(armR=(.9, .5, 1.0, .9, 0), armL=(.8, .6, .9, 1.0, 0), chest=(0, -.6), legR=(.75, .35, .5, .2, .2), legL=(.1, .35, -.3, .2, .3)),
 hug=dict(armR=(1.35, .9, 1.9, 1.1, 0), armL=(1.35, .9, 1.9, 1.1, 0), chest=(0, .15), **LEGS))
P['walkB'] = mirror(P['walkA'])
RIVER = (-10.0, 3.0, -20.0); MEADOW = [-6, 6, 9, 0, 0, 0, 0, 1]; DAY = [-6, 5, 8]
def sky(k): return [-6, 5, 8, 0, 0, k]
rng = np.random.default_rng(4)
CL = [(rng.uniform(-2.6, 2.6), rng.uniform(0, 14), rng.uniform(-6, -2), rng.uniform(.5, 1.1)) for _ in range(8)]
def clouds(d, y=31.0, far=0.0, skip=(1,)):
    """clouds streaming past; d = distance travelled (+ falling, - rising)"""
    return [puff((x*1.3, (y0+d) % 14+y-7.5, zc-1.2-far), sc, seed=j+1) for j, (x, y0, zc, sc) in enumerate(CL) if j not in skip]

def shk(t, t0, a=.10): e = t-t0; return a*math.exp(-9*e)*math.sin(75*e) if e > 0 else 0
HY = 31.0
def heaven(gx=0.0):
    return [prop37('gate', (gx, HY-.1, -4.2), 0, 2.3)]+[puff((x, HY-.42*k_, z), k_, seed=i+3) for i, (x, z, k_) in enumerate([(-1.7, -.9, 1.35), (0, -.8, 1.55), (1.7, -.9, 1.35), (-.9, .5, 1.1), (.9, .5, 1.1), (-2.9, -2.6, 1.5), (2.9, -2.6, 1.5), (0, -2.8, 1.6)])]
